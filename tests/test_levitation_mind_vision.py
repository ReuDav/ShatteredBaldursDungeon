"""Focused regression tests for levitation and Mind Vision.

These tests lock down three behaviours that are easy to break while touching
movement, status expiry or the minimap:

* a levitating hero crosses a chasm, while a normal hero stops at its edge;
* an expiring levitation over the void deals exactly half max HP, but God Mode
  and the Ankh's invulnerability window both prevent the damage;
* Mind Vision reveals enemies (and the stairs) on the minimap even when the
  tiles are outside the current field of view.
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

pygame.init()

from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL, Level  # noqa: E402
from game.data.zones import zone_for  # noqa: E402
from game.ui.minimap import Minimap  # noqa: E402


def open_level() -> Level:
    tiles = [[WALL for _ in range(22)] for _ in range(16)]
    for y in range(2, 12):
        for x in range(2, 20):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (6 * TILE, 7 * TILE),
                 (18 * TILE, 11 * TILE), 3)


def chasm_corridor() -> tuple[Level, Player]:
    """A room split in two by a full-height chasm at x=9."""
    tiles = [[WALL for _ in range(20)] for _ in range(14)]
    for y in range(2, 12):
        for x in range(2, 18):
            tiles[y][x] = FLOOR
        tiles[y][9] = CHASM
    level = Level(1, zone_for(1), tiles, [], (4.5 * TILE, 7.5 * TILE),
                  (16.5 * TILE, 7.5 * TILE), 5)
    return level, Player(*level.start)


def fresh_engine() -> tuple[Level, Player, CombatEngine]:
    level = open_level()
    player = Player(*level.start)
    engine = CombatEngine(level, player, CombatLog(), seed=61)
    return level, player, engine


def enemy_at(x: float, y: float) -> Monster:
    return Monster(x, y, name="Teszt árny", team="enemy", max_hp=10, ac=10,
                   thac0=20, attack=None, ai_kind="stationary", sprite="rat")


class TestLevitationCrossing(unittest.TestCase):
    def test_levitating_hero_crosses_the_chasm(self):
        level, player = chasm_corridor()
        player.statuses.add(make_effect("levitate", duration=30.0))
        crossed_void = False
        for _ in range(300):
            player.move(level, 1.0, 0.0, 1.0 / 30.0)
            if level.tile_at_px(player.x, player.y) == CHASM:
                crossed_void = True
        self.assertTrue(crossed_void, "a hős nem lépett a szakadék fölé")
        self.assertGreater(player.x, 10 * TILE,
                           "a hős nem jutott át a szakadék túloldalára")

    def test_without_levitation_the_hero_stops_at_the_edge(self):
        level, player = chasm_corridor()
        for _ in range(300):
            player.move(level, 1.0, 0.0, 1.0 / 30.0)
        self.assertLess(player.x, 9 * TILE)
        self.assertNotEqual(level.tile_at_px(player.x, player.y), CHASM)


class TestLevitationExpiry(unittest.TestCase):
    def _expire_over_chasm(self, level, player, engine) -> None:
        tx, ty = 10, 10
        level.tiles[ty][tx] = CHASM
        player.x, player.y = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        player.statuses.add(make_effect("levitate", duration=0.01))
        engine.update(0.05)

    def test_normal_hero_loses_exactly_half_max_hp_and_lands_on_a_ledge(self):
        level, player, engine = fresh_engine()
        expected = max(1, int(round(player.max_hp * 0.5)))
        hp_before = player.hp
        self._expire_over_chasm(level, player, engine)
        self.assertTrue(player.alive)
        self.assertEqual(hp_before - player.hp, expected)
        self.assertFalse(player.statuses.has("levitate"))
        self.assertNotEqual(level.tile_at_px(player.x, player.y), CHASM)

    def test_godmode_prevents_the_expiry_fall_damage(self):
        level, player, engine = fresh_engine()
        player.godmode = True
        hp_before = player.hp
        self._expire_over_chasm(level, player, engine)
        self.assertTrue(player.alive)
        self.assertEqual(player.hp, hp_before)
        self.assertNotEqual(level.tile_at_px(player.x, player.y), CHASM)

    def test_ankh_invulnerability_prevents_the_expiry_fall_damage(self):
        level, player, engine = fresh_engine()
        player.invulnerable_timer = 5.0
        hp_before = player.hp
        self._expire_over_chasm(level, player, engine)
        self.assertTrue(player.alive)
        self.assertEqual(player.hp, hp_before)
        self.assertNotEqual(level.tile_at_px(player.x, player.y), CHASM)


class TestMindVisionMinimap(unittest.TestCase):
    def _draw(self, level: Level, player: Player) -> tuple[pygame.Surface, Minimap]:
        surface = pygame.Surface((640, 480))
        surface.fill((0, 0, 0))
        minimap = Minimap()
        minimap.draw(surface, level, player, (400, 10))
        return surface, minimap

    @staticmethod
    def _pixel(surface, minimap, x: float, y: float) -> tuple[int, int, int]:
        px = int(minimap.origin[0] + (x / TILE) * minimap.cell)
        py = int(minimap.origin[1] + (y / TILE) * minimap.cell)
        return tuple(surface.get_at((px, py))[:3])

    def test_enemy_behind_a_wall_appears_only_with_mind_vision(self):
        level = open_level()
        player = Player(*level.start)
        # A wall column keeps the enemy out of the current field of view.
        for y in range(2, 12):
            level.tiles[y][11] = WALL
        enemy = enemy_at(16.5 * TILE, 7.5 * TILE)
        level.entities.append(enemy)
        level.explored = {(x, y) for y in range(2, 12) for x in range(2, 20)}
        level.visible = {(x, y) for y in range(3, 11) for x in range(3, 10)}
        self.assertNotIn((int(enemy.x // TILE), int(enemy.y // TILE)),
                         level.visible)

        surface, minimap = self._draw(level, player)
        without = self._pixel(surface, minimap, enemy.x, enemy.y)
        self.assertNotEqual(without, (118, 216, 214),
                            "elmevízió nélkül a fal mögötti ellenfél látszott")

        player.statuses.add(make_effect("mind_vision", duration=20.0))
        surface, minimap = self._draw(level, player)
        with_vision = self._pixel(surface, minimap, enemy.x, enemy.y)
        self.assertEqual(with_vision, (118, 216, 214),
                         "elmevízió alatt nem jelent meg a fal mögötti ellenfél")

    def test_mind_vision_also_marks_unexplored_stairs(self):
        level = open_level()
        player = Player(*level.start)
        level.visible = set()
        stairs_tile = (int(level.stairs[0] // TILE), int(level.stairs[1] // TILE))
        level.explored.discard(stairs_tile)

        surface, minimap = self._draw(level, player)
        without = self._pixel(surface, minimap, *level.stairs)
        self.assertNotEqual(without, (242, 190, 86),
                            "a fel nem tárt lépcső elmevízió nélkül látszott")

        player.statuses.add(make_effect("mind_vision", duration=20.0))
        surface, minimap = self._draw(level, player)
        with_vision = self._pixel(surface, minimap, *level.stairs)
        self.assertEqual(with_vision, (242, 190, 86),
                         "elmevízió alatt nem jelent meg a fel nem tárt lépcső")


if __name__ == "__main__":
    unittest.main()
