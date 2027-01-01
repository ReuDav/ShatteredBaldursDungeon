"""Tengu's changing prison, his tools, and saving in the middle of it."""

import random
import unittest
from collections import deque

from game.config import TILE
from game.core import tengu_fight as T
from game.core.combat_engine import CombatEngine
from game.core.dungeon_generator import DungeonGenerator
from game.core.combat_log import CombatLog
from game.core.pathfinding import find_path
from game.core.player import Player
from game.core.stairwell import at_the_bottom, height_at
from game.core.world import STAIRS
from game.core.save_txt import _decode_floor_state, _encode_floor_state


def start(seed=7):
    level = DungeonGenerator(seed=seed).generate(10)
    player = Player(*level.start)
    player.max_hp = player.hp = 5000
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine, level.tengu_fight, level.boss


def put(level, player, tile):
    player.x, player.y = T.middle(tile)
    level.update_fov(player.x, player.y, force=True)


def run(engine, seconds, dt=0.05):
    for _ in range(int(round(seconds / dt))):
        engine.update(dt)


def to_arena(seed=7):
    level, player, engine, fight, boss = start(seed)
    put(level, player, (10, 25))
    run(engine, 0.1)
    boss.hp = 100
    run(engine, T.CONTROL_AT + 0.3)
    put(level, player, T.CORRIDOR_DOOR)
    run(engine, 0.1)
    return level, player, engine, fight, boss


class TestTheWay(unittest.TestCase):
    def test_every_floor_ten_has_the_changing_prison(self):
        for seed in range(25):
            self.assertIsNotNone(DungeonGenerator(seed=seed).generate(10).tengu_fight, seed)

    def test_a_clear_way_to_tengu_always_remains(self):
        level, player, engine, fight, boss = start()
        put(level, player, (10, 24))
        run(engine, 0.1)
        rng = random.Random(3)
        cells = fight._cell_tiles()
        for _ in range(400):
            boss.hp = rng.randint(101, 199)
            hero, his = rng.sample(cells, 2)
            player.x, player.y = T.middle(hero)
            boss.x, boss.y = T.middle(his)
            fight.lay_traps(engine)
            trapped = {T.tile_of(trap) for trap in fight.traps}
            self.assertFalse(trapped & {hero, his})
            seen, queue = {hero}, deque([hero])
            while queue:
                x, y = queue.popleft()
                for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if near in cells and near not in seen and near not in trapped:
                        seen.add(near)
                        queue.append(near)
            self.assertIn(his, seen)

    def test_walking_the_clear_way_springs_nothing(self):
        level, player, engine, fight, boss = start()
        put(level, player, (8, 24))
        run(engine, 0.1)
        boss.no_ai = True
        for _ in range(20):
            player.x, player.y = T.middle((8, 24))
            boss.x, boss.y = T.middle((13, 30))
            boss.hp = boss.max_hp * 0.55
            fight.lay_traps(engine)
            way = find_path(level, player.x, player.y, boss.x, boss.y, player.radius,
                            avoid=frozenset(T.tile_of(t) for t in fight.traps))
            for x, y in way:
                sx, sy = player.x, player.y
                for step in range(1, 9):
                    player.x, player.y = sx + (x - sx) * step / 8, sy + (y - sy) * step / 8
                    fight._tick_traps(engine, 0.01)
            self.assertTrue(all(trap.armed for trap in fight.traps))
        self.assertFalse(player.statuses.has("poison"))

    def test_a_trap_poisons_and_traps_fade_from_sight(self):
        level, player, engine, fight, boss = start()
        put(level, player, (10, 24))
        run(engine, 0.1)
        boss.no_ai = True
        fight.lay_traps(engine)
        self.assertEqual(len(fight.shown_traps(player)), len(fight.traps))
        run(engine, T.TRAP_SHOWN + 0.2)
        self.assertLess(len(fight.shown_traps(player)), len(fight.traps))
        trap = fight.traps[0]
        player.x, player.y = trap.x, trap.y
        engine.update(0.05)
        self.assertTrue(player.statuses.has("poison"))


class TestTheFight(unittest.TestCase):
    def test_he_always_wears_the_red_sash(self):
        for seed in range(4):
            self.assertEqual(start(seed)[4].accent_color, T.OUTFITS[0])

    def test_he_waits_unseen_and_bolts_the_door(self):
        level, player, engine, fight, boss = start()
        run(engine, 1.0)
        self.assertTrue(boss.concealed)
        self.assertNotIn(boss, engine.all_entities())
        put(level, player, (10, 24))
        run(engine, 0.1)
        self.assertEqual(fight.state, "cell")
        self.assertFalse(boss.concealed)
        self.assertFalse(level.can_stand(*T.middle(T.CELL_DOOR), 11))
        self.assertGreater(boss.distance_tiles(player), 2.5)

    def test_one_blow_never_crosses_two_marks(self):
        level, player, engine, _fight, boss = start()
        put(level, player, (10, 24))
        run(engine, 0.1)
        seen = []
        while boss.hp > 100:
            engine.apply_damage(boss, 500, "physical", player)
            seen.append(boss.hp)
            engine.update(0.05)
        self.assertEqual(seen, [176, 151, 126, 101, 100])

    def test_every_wound_moves_him_and_lays_new_traps(self):
        level, player, engine, fight, boss = start()
        put(level, player, (10, 24))
        run(engine, 0.1)
        before, amounts = (boss.x, boss.y), []
        for _ in range(4):
            engine.apply_damage(boss, 500, "physical", player)
            engine.update(0.05)
            self.assertNotEqual((boss.x, boss.y), before)
            self.assertGreater(boss.distance_tiles(player), 3.4)
            before = (boss.x, boss.y)
            amounts.append(len(fight.traps))
        self.assertGreater(amounts[-1], amounts[0])

    def test_half_health_blinds_and_changes_the_floor_twice(self):
        level, player, engine, fight, boss = start()
        put(level, player, (10, 25))
        run(engine, 0.1)
        boss.hp = 100
        run(engine, 0.1)
        self.assertTrue(fight.scene_running)
        self.assertEqual(engine.apply_damage(boss, 50, "physical", player), 0)
        run(engine, T.BANG_AT)
        self.assertEqual(engine.flash_alpha, 255)
        self.assertEqual(fight.layout, "pause")
        self.assertTrue(boss.concealed)
        run(engine, T.CONTROL_AT)
        self.assertFalse(fight.scene_running)
        self.assertEqual(engine.flash_alpha, 0)
        # The door is open and the way back to the start can be walked.
        way = find_path(level, player.x, player.y, *T.middle(T.CORRIDOR_DOOR), player.radius)
        self.assertTrue(way)
        self.assertEqual(level.tile(10, 4), T.WALL)
        put(level, player, T.CORRIDOR_DOOR)
        run(engine, 0.1)
        self.assertEqual((fight.state, fight.layout), ("arena", "arena"))
        self.assertFalse(boss.concealed)
        self.assertEqual(boss.hp, 100)
        open_tiles = sum(tile in T.WALKABLE for row in level.tiles for tile in row)
        self.assertGreater(open_tiles, 150)         # the cell had 49

    def test_death_brings_back_the_prison_and_opens_the_way_down(self):
        level, player, engine, fight, boss = to_arena()
        for _ in range(20):
            engine.apply_damage(boss, 500, "physical", player)
            engine.update(0.05)
        self.assertFalse(boss.alive)
        self.assertEqual(fight.state, "won")
        self.assertFalse(level.exit_locked)
        self.assertEqual([item.key for item in level.items], ["tengu_mask"])
        self.assertTrue(find_path(level, player.x, player.y, *level.stairs, player.radius))
        # Two tiles wide, and lower with every step.
        x, y, w, h = level.stairwell
        self.assertEqual(w, 2)
        self.assertTrue(all(level.tile(x + i, y + j) == STAIRS for i in range(w) for j in range(h)))
        heights = [height_at(level, (x + 1) * TILE, (y + i * 0.25) * TILE) for i in range(4 * h + 1)]
        self.assertEqual(heights, sorted(heights, reverse=True))
        self.assertEqual((heights[0], round(heights[-1], 6)), (0.0, -2.4))
        self.assertTrue(level.can_stand(*level.landing, player.radius))
        self.assertFalse(at_the_bottom(level, *level.landing))
        self.assertTrue(at_the_bottom(level, *level.stairs))
        self.assertTrue(find_path(level, player.x, player.y, *level.stairs_up, player.radius))
        item = level.items[0]
        self.assertTrue(find_path(level, player.x, player.y, item.x, item.y, player.radius))


class TestHisTools(unittest.TestCase):
    def quiet_arena(self):
        level, player, engine, fight, boss = to_arena()
        boss.turn_timer = 1e9
        boss.attack_cooldown = 1e9
        return level, player, engine, boss

    def test_the_bomb_counts_down_and_reaches_two_tiles(self):
        level, player, engine, boss = self.quiet_arena()
        self.assertTrue(boss.throw_bomb(engine))
        bomb = boss.bombs[0]
        run(engine, 2.9)
        self.assertEqual(player.hp, player.max_hp)
        run(engine, 1.0)
        self.assertLess(player.hp, player.max_hp)
        self.assertFalse(boss.bombs)
        hp = player.hp
        boss.throw_bomb(engine)
        bomb = boss.bombs[0]
        far = next(tile for tile in ((10, 14), (4, 8), (16, 8)) if tile not in bomb["cells"])
        put(level, player, far)
        run(engine, 4.0)
        self.assertEqual(player.hp, hp)

    def test_the_fire_wave_widens_and_burns(self):
        level, player, engine, boss = self.quiet_arena()
        self.assertTrue(boss.throw_fire(engine))
        wave, widths = boss.waves[0], []
        for _ in range(100):
            engine.update(0.05)
            widths.append(len(wave["warm"]))
            if player.statuses.has("burn"):
                break
        self.assertGreater(max(widths), 5)
        self.assertTrue(player.statuses.has("burn"))
        self.assertFalse(boss.statuses.has("burn"))
        run(engine, 15.0)
        self.assertFalse(boss.waves)

    def test_the_crystal_strikes_four_lines_once_a_second(self):
        level, player, engine, boss = self.quiet_arena()
        self.assertTrue(boss.throw_crystal(engine))
        crystal = boss.shockers[0]
        put(level, player, (4, 12))
        axes = []
        for _ in range(110):
            struck = crystal["struck"]
            engine.update(0.05)
            if crystal["struck"] < struck:
                axes.append((crystal["last"], engine.time))
        self.assertGreaterEqual(len(axes), 4)
        self.assertEqual({axis for axis, _time in axes[:4]}, {0, 1, 2, 3})
        for (a, t0), (b, t1) in zip(axes, axes[1:]):
            self.assertEqual(b, (a + 1) % 4)
            self.assertAlmostEqual(t1 - t0, 1.0, delta=0.06)
        # Only the line that is struck hurts, and beside it one is safe.
        axis = crystal["axis"]
        line = boss.crystal_line(level, crystal, axis)
        self.assertGreater(len(line), 3)
        hp = player.hp
        put(level, player, line[1])
        run(engine, 1.0)
        self.assertLess(player.hp, hp)

    def test_more_jumps_mean_more_tools(self):
        boss = to_arena()[4]
        wanted = []
        for boss.arena_jumps in range(5):
            wanted.append(boss._wanted_uses())
        self.assertEqual(wanted, [1, 3, 5, 8, 11])      # as in SPD


class TestSaving(unittest.TestCase):
    def reload(self, level, seed=7):
        state = _decode_floor_state(_encode_floor_state(level.snapshot_state())[12:])
        fresh = DungeonGenerator(seed=seed).generate(10)
        fresh.apply_state(state)
        return fresh

    def test_a_fight_in_the_cell_starts_again_at_its_door(self):
        level, player, engine, _fight, boss = start()
        put(level, player, (10, 24))
        run(engine, 0.1)
        engine.apply_damage(boss, 500, "physical", player)
        fresh = self.reload(level)
        self.assertEqual((fresh.tengu_fight.state, fresh.boss.hp), ("start", boss.hp))
        self.assertTrue(fresh.can_stand(*T.middle(T.CELL_DOOR), 8))     # no second key needed

    def test_the_arena_and_the_open_prison_come_back(self):
        level, player, engine, fight, boss = to_arena()
        fresh = self.reload(level)
        self.assertEqual(fresh.tengu_fight.state, "arena")
        self.assertEqual(fresh.tiles, level.tiles)
        self.assertFalse(fresh.boss.concealed)
        for _ in range(20):
            engine.apply_damage(boss, 500, "physical", player)
            engine.update(0.05)
        fresh = self.reload(level)
        self.assertEqual(fresh.tengu_fight.state, "won")
        self.assertEqual(fresh.tiles, level.tiles)
        self.assertEqual(fresh.stairs, level.stairs)
        self.assertFalse(fresh.exit_locked)
        self.assertEqual([item.key for item in fresh.items], ["tengu_mask"])


if __name__ == "__main__":
    unittest.main()
