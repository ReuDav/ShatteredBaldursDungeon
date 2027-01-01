"""Tests for the DM-300 reference arena, supercharge and the Dwarf King's
Life Link / invulnerability rules.

Covers:
* the fixed 33x42 floor-15 arena (octagonal hall, symmetric pillars and
  statues, no rotated hook/pinwheel mask, gate, pylons, vents),
* per-seed water blocks / iron X wires on valid floor tiles, no gold nuggets,
* the metal gate blocking until DM-300 dies and the one-tile red carpet strip,
* DM-300's HP bar grey -> red rule and wall breaking,
* the Dwarf King's Life Link beams, guard shield and grey -> red HP bar rule.
"""

from __future__ import annotations

import os
import unittest

from game.ui.hud import boss_bar_engaged

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.dm300 import DM300, Pylon, maybe_spawn_dm300  # noqa: E402
from game.bosses.dwarf_king import DwarfKing  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from collections import deque  # noqa: E402

from game.core.world import FLOOR, PILLAR, STATUE, WATER, WALL  # noqa: E402
from game.data.spd_boss_layouts import BOSS_LAYOUTS  # noqa: E402
from game.ui import hud as HUD  # noqa: E402
from game.ui import theme as T  # noqa: E402


def _engine(floor: int, seed: int = 4242):
    level = DungeonGenerator(seed).generate(floor)
    player = Player(level.start[0], level.start[1], "harcos")
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


def _gather_court(engine):
    """Let the shielded king call his four guards, one omen after another."""
    king = engine.level.boss
    engine.update(0.05)
    king.court_called = True
    for _ in range(400):
        if king.guards_summoned >= king.GUARD_COUNT:
            break
        king.update_boss(0.05, engine)
    return king


class TestDM300ReferenceArena(unittest.TestCase):
    SEEDS = (1, 7, 99, 4242)
    CORNERS = ((4, 13), (28, 13), (4, 37), (28, 37))

    def test_full_scale_33x42_arena_centre_and_corner_crystals(self):
        levels = [DungeonGenerator(seed).generate(15) for seed in self.SEEDS]
        spec = BOSS_LAYOUTS[15]
        self.assertEqual((spec.width, spec.height), (33, 42))
        base_walls = None
        for level in levels:
            self.assertEqual((level.w, level.h), (spec.width, spec.height))
            walls = frozenset(
                (tx, ty) for ty in range(level.h) for tx in range(level.w)
                if level.tile(tx, ty) == WALL)
            if base_walls is None:
                base_walls = walls
            self.assertEqual(walls, base_walls)
            # Arena 27x27 with the descending stairs / spawn at its exact centre.
            ax, ay, aw, ah = spec.arena
            self.assertEqual((aw, ah), (27, 27))
            self.assertEqual((ax + aw // 2, ay + ah // 2), (16, 25))
            self.assertEqual(level.arena_room.center, (16, 25))
            self.assertEqual((int(level.start[0] // TILE),
                              int(level.start[1] // TILE)), (16, 25))
            self.assertEqual((int(level.stairs[0] // TILE),
                              int(level.stairs[1] // TILE)), (16, 1))
            self.assertEqual(level.tile(16, 25), FLOOR)
            # Exactly four blue corner crystals, no sand pylons, no traps.
            crystals = [e for e in level.entities
                        if getattr(e, "is_crystal", False)]
            self.assertEqual(len(crystals), 4)
            self.assertEqual(sorted(c.tile for c in crystals),
                             sorted(self.CORNERS))
            self.assertEqual(tuple(level.crystal_tiles), self.CORNERS)
            self.assertFalse(set(level.pylons) & level.solid_props)
            for tile in self.CORNERS:
                self.assertEqual(level.tile(*tile), FLOOR)
            self.assertEqual(level.traps, [], "zero-trap rule on floor 15")
            # Gate row 13 (5 tiles), vents and the red carpet strip source.
            self.assertEqual(tuple(level.boss_gate_tiles),
                             ((14, 13), (15, 13), (16, 13), (17, 13), (18, 13)))
            self.assertEqual(tuple(level.vents), spec.vents)
            for tx, ty in (*level.boss_gate_tiles, *level.vents):
                self.assertEqual(level.tile(tx, ty), FLOOR)
            # Centre is safe footing: 3x3 free around the spawn.
            for ox in range(-1, 2):
                for oy in range(-1, 2):
                    spot = (16 + ox, 25 + oy)
                    self.assertEqual(level.tile(*spot), FLOOR, spot)
                    self.assertNotIn(spot, level.solid_props)

    def test_water_and_many_wires_vary_by_seed_on_valid_tiles(self):
        levels = [DungeonGenerator(seed).generate(15) for seed in self.SEEDS]
        water_sets = [
            frozenset((tx, ty) for ty in range(level.h)
                      for tx in range(level.w) if level.tile(tx, ty) == WATER)
            for level in levels
        ]
        wire_sets = [frozenset(level.exposed_wires) for level in levels]
        self.assertGreater(len(set(water_sets)), 1, "water must vary by seed")
        self.assertGreater(len(set(wire_sets)), 1, "wires must vary by seed")

        for level, water, wires in zip(levels, water_sets, wire_sets):
            self.assertFalse(getattr(level, "gold_ore", ()))
            arena = level.arena_room
            pinned = set(level.crystal_tiles) | set(level.vents)
            pinned.update(level.boss_gate_tiles)
            if level.boss is not None:
                pinned.add((int(level.boss.x // TILE),
                            int(level.boss.y // TILE)))
            pinned.add((int(level.start[0] // TILE), int(level.start[1] // TILE)))
            pinned.add((int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)))
            pinned.update(level.boss_carpet_tiles)
            pinned.update(level.torch_tiles)
            for tile in water | wires:
                self.assertTrue(arena.contains(*tile), tile)
                self.assertNotIn(tile, pinned)
            self.assertFalse(water & wires)
            self.assertGreaterEqual(len(water), 12)
            self.assertLessEqual(len(water), 28)
            self.assertGreaterEqual(len(wires), 30)
            self.assertLessEqual(len(wires), 38)
            for tx, ty in water:
                self.assertEqual(level.tile(tx, ty), WATER)
            for tx, ty in wires:
                self.assertEqual(level.tile(tx, ty), FLOOR, (tx, ty))

    def test_dry_routes_reach_crystals_the_gate_and_stairs(self):
        for seed in (1, 2, 3, 7, 99, 4242, 77, 90210):
            level = DungeonGenerator(seed).generate(15)
            with self.subTest(seed=seed):
                start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
                blocked = {WATER, PILLAR, STATUE, WALL}
                seen = {start}
                queue = deque([start])
                while queue:
                    tx, ty = queue.popleft()
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = tx + ox, ty + oy
                        if ((nx, ny) in seen or not level.in_bounds(nx, ny)
                                or (nx, ny) in level.solid_props
                                or level.tile(nx, ny) in blocked):
                            continue
                        seen.add((nx, ny))
                        queue.append((nx, ny))
                self.assertIn((int(level.stairs[0] // TILE),
                               int(level.stairs[1] // TILE)), seen)
                if level.boss is not None:
                    bx, by = (int(level.boss.x // TILE),
                              int(level.boss.y // TILE))
                    self.assertIn((bx, by), seen)
                for gate in level.boss_gate_tiles:
                    self.assertIn(tuple(gate), seen)
                for px, py in level.crystal_tiles:
                    approaches = {
                        (px + ox, py + oy)
                        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if level.tile(px + ox, py + oy) == FLOOR
                    }
                    self.assertTrue(approaches & seen,
                                    f"crystal {(px, py)} is cut off (seed {seed})")

    def test_gate_blocks_until_death_then_red_carpet_strip_leads_the_way(self):
        level = DungeonGenerator(4242).generate(15)
        self.assertTrue(level.exit_locked)
        gx, gy = level.boss_gate_tiles[2]
        cx, cy = (gx + 0.5) * TILE, (gy + 0.5) * TILE
        self.assertFalse(level.can_stand(cx, cy, 10))
        self.assertTrue(level.blocks_sight(gx, gy))
        strip = list(level.boss_carpet_tiles)
        self.assertTrue(strip)
        # The dwarven carpet blocks stay visible during the boss fight, the
        # gate-sink cutscene and after the exit unlocks.
        for tile in strip:
            self.assertEqual(level.carpets.get(tile), "hall")

        level.unlock_exit()
        self.assertFalse(level.exit_locked)
        self.assertTrue(level.can_stand(cx, cy, 10))
        self.assertFalse(level.blocks_sight(gx, gy))
        strip = list(level.boss_carpet_tiles)
        self.assertTrue(strip)
        self.assertEqual({tx for tx, _ty in strip}, {gx},
                         "the carpet strip is exactly one tile wide")
        ys = sorted(ty for _tx, ty in strip)
        self.assertEqual(ys, list(range(ys[0], ys[-1] + 1)),
                         "the carpet strip is contiguous from gate toward the stairs")
        self.assertEqual(ys[0], level.stairs[1] // TILE)
        self.assertEqual(ys[-1], gy)
        for tile in strip:
            self.assertEqual(level.carpets.get(tile), "hall")
        for _tx, ty in strip:
            self.assertNotIn((gx - 1, ty), level.carpets)
            self.assertNotIn((gx + 1, ty), level.carpets)

    def test_gate_and_carpet_survive_a_floor_state_round_trip(self):
        level = DungeonGenerator(4242).generate(15)
        level.unlock_exit()
        state = level.snapshot_state()
        fresh = DungeonGenerator(4242).generate(15)
        fresh.apply_state(state)
        self.assertFalse(fresh.exit_locked)
        # The opened gate is gone for good, not standing there unlocked.
        self.assertEqual(fresh.boss_gate_tiles, [])
        gx, gy = level.boss_gate_tiles[2]
        self.assertTrue(fresh.can_stand((gx + 0.5) * TILE, (gy + 0.5) * TILE, 10))
        for tile in fresh.boss_carpet_tiles:
            self.assertEqual(fresh.carpets.get(tile), "hall")
        self.assertEqual(fresh.traps, [])


class TestDM300Mechanics(unittest.TestCase):
    def test_hp_bar_grey_while_invulnerable_and_red_when_vulnerable(self):
        level, player, engine = _engine(15)
        self.assertIsNone(level.boss, "DM-300 is deferred before sight")
        self.assertFalse(boss_bar_engaged(level, level.boss, player))
        boss = maybe_spawn_dm300(engine, force=True)
        self.assertIsInstance(boss, DM300)
        self.assertEqual(HUD.boss_bar_color(boss), T.BLOOD)
        self.assertTrue(boss_bar_engaged(level, boss, player))
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        self.assertTrue(boss.supercharged)
        self.assertTrue(boss.invulnerable)
        self.assertEqual(HUD.boss_bar_color(boss), T.INVULN_GREY)
        crystal = boss.active_crystal
        while crystal.alive:
            engine.apply_damage(crystal, 15, "physical", player)
        engine.update(0.05)
        self.assertFalse(boss.invulnerable)
        self.assertEqual(HUD.boss_bar_color(boss), T.BLOOD)

    def test_pursuit_breaks_an_inner_wall_with_a_2_5_second_cooldown(self):
        level, player, engine = _engine(15)
        boss = maybe_spawn_dm300(engine, force=True)
        self.assertIsInstance(boss, DM300)
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        self.assertTrue(boss.supercharged)
        # (16, 20) is an inner wall of the entrance cross structure.
        boss.x, boss.y = (16 + 0.5) * TILE, (19 + 0.5) * TILE
        player.x, player.y = (16 + 0.5) * TILE, (24 + 0.5) * TILE
        self.assertEqual(level.tile(16, 20), WALL)
        version = level.topology_version
        boss.on_crystal_struck(engine, boss.active_crystal, player)
        boss.charging = False
        boss.break_timer = 0.0
        self.assertTrue(boss.pursuing)
        boss._update_pursuit(0.05, engine)
        self.assertEqual(boss.pursuit_target, (player.x, player.y))
        boss._update_wall_breaking(0.05, engine)
        self.assertEqual(level.tile(16, 20), FLOOR)
        self.assertGreater(level.topology_version, version)
        self.assertEqual(boss.WALL_BREAK_COOLDOWN, 2.5)
        self.assertAlmostEqual(boss.break_timer, 2.5, places=2)
        self.assertIn((16, 20), level.destroyed_walls)
        # The destroyed wall persists in the floor state.
        state = level.snapshot_state()
        fresh = DungeonGenerator(4242).generate(15)
        fresh.apply_state(state)
        self.assertEqual(fresh.tile(16, 20), FLOOR)
        self.assertIn((16, 20), fresh.destroyed_walls)


class TestDwarfKingLifeLink(unittest.TestCase):
    def test_four_guards_shield_the_king_and_only_two_are_linked(self):
        level, player, engine = _engine(20)
        king = level.boss
        self.assertIsInstance(king, DwarfKing)
        engine.update(0.05)
        self.assertEqual(king.guards, [], "no instant court at the start")
        self.assertTrue(king.throne_shielded)
        _gather_court(engine)
        self.assertEqual(len(king.guards), 4)
        self.assertEqual(len(king.life_links), 2)
        self.assertTrue(king.invulnerable)
        self.assertEqual(HUD.boss_bar_color(king), T.INVULN_GREY)
        self.assertEqual(engine.apply_damage(king, 50, "physical", player), 0)
        self.assertEqual(king.hp, king.max_hp)
        for guard in list(king.guards):
            engine.apply_damage(guard, 999, "physical", player)
        king.update_boss(0.05, engine)
        self.assertFalse(king.throne_shielded)
        self.assertFalse(king.invulnerable)
        self.assertEqual(HUD.boss_bar_color(king), T.BLOOD)

    def test_hitting_a_linked_minion_wounds_the_king_too(self):
        level, player, engine = _engine(20)
        king = _gather_court(engine)
        linked = king.life_links[0]
        dealt = engine.apply_damage(linked, 6, "physical", player)
        self.assertGreater(dealt, 0)
        self.assertEqual((king.hp, king.owed), (king.max_hp, dealt))
        free = next(g for g in king.guards if g not in king.life_links)
        engine.apply_damage(free, 6, "physical", player)
        self.assertEqual(king.owed, dealt)
        for _ in range(21):
            king.update_boss(0.05, engine)
        self.assertEqual(king.hp, king.max_hp - min(3, dealt))

    def test_renderer_draws_life_links_without_errors(self):
        """Full headless draw with active beams and the reference arena."""
        from game.game import Game
        game = Game(seed=20)
        game.start_new_game("harcos", seed=20)
        game.load_floor(20)
        game.engine.update(0.05)
        king = _gather_court(game.engine)
        self.assertEqual(len(king.life_links), 2)
        game.draw()             # must not raise with pink Life Link beams
        game.load_floor(15)
        game.engine.update(0.05)
        boss = game.level.boss
        self.assertIsNone(boss, "DM-300 absent before crystal sight")
        game.draw()             # deferred boss + four blue corner crystals
        boss = maybe_spawn_dm300(game.engine, force=True)
        self.assertFalse(boss.dormant)
        boss.hp = boss.thresholds[0]
        game.engine.update(0.05)
        self.assertTrue(boss.supercharged)
        game.draw()             # electrified wires/water + gate + crystals


if __name__ == "__main__":
    unittest.main()
