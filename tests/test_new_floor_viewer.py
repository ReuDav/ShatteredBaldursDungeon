"""Focused tests for NewFloorViewer.

They cover the viewer's hard promises:
* every floor 1..26 loads into a live, playable level;
* stamina never drains (even while sprinting);
* damage is swallowed from monsters, traps (including the grim trap's
  instant-death branch) and chasm falls;
* stairs and direct floor jumps work without locking or ending the run.
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.config import TILE
from game.core.world import CHASM, FLOOR, Trap, WALKABLE
from game.data.traps import TRAP_TYPES
from game.game import Game


def make_viewer_game(seed: int = 4242, depth: int = 12) -> Game:
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.start_floor_viewer(depth=depth)
    game.audio.muted = True
    return game


def find_chasm_edge(level):
    """Return ((floor_tx, floor_ty), (chasm_tx, chasm_ty)) or None."""
    for ty in range(1, level.h - 1):
        for tx in range(1, level.w - 1):
            if level.tile(tx, ty) != CHASM:
                continue
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = tx + ox, ty + oy
                if level.tile(nx, ny) == FLOOR:
                    return (nx, ny), (tx, ty)
    return None


class _AlwaysFailRoller:
    """A saving throw roller that always rolls a natural 1."""

    def d20(self):
        return 1


class _AlwaysProcRng:
    """A random source that always triggers the grim trap execution roll."""

    def random(self):
        return 0.0


class TestViewerFloors(unittest.TestCase):
    def test_all_26_floors_load(self):
        game = make_viewer_game(seed=4242, depth=1)
        viewer = game.viewer
        self.assertIsNotNone(viewer)
        for floor in range(1, 27):
            viewer.change_floor(floor)
            with self.subTest(floor=floor):
                self.assertEqual(game.floor, floor)
                self.assertIsNotNone(game.level)
                self.assertEqual(game.level.floor, floor)
                self.assertIn(game.player, game.level.entities)
                self.assertEqual(game.state, "playing")
                self.assertTrue(game.floor_viewer)
                self.assertTrue(game.player.viewer_invulnerable)
                self.assertTrue(game.player.godmode)
                self.assertEqual(game.player.hp, game.player.max_hp)
                self.assertEqual(game.player.stamina, game.player.max_stamina)
                self.assertTrue(game.level.can_stand(
                    game.player.x, game.player.y, game.player.radius))

    def test_floor_bounds_are_clamped(self):
        game = make_viewer_game(seed=7, depth=12)
        viewer = game.viewer
        viewer.change_floor(0)
        self.assertEqual(game.floor, 1)
        viewer.change_floor(99)
        self.assertEqual(game.floor, 26)
        self.assertEqual(viewer.MAX_FLOOR, 26)


class TestViewerStamina(unittest.TestCase):
    def test_viewer_tick_refills_stamina_and_clears_exhaustion(self):
        game = make_viewer_game(seed=11)
        player = game.player
        player.stamina = 0.0
        player.stamina_exhausted = True
        player.stamina_delay = 10.0
        game.viewer.tick(0.5)
        self.assertEqual(player.stamina, float(player.max_stamina))
        self.assertFalse(player.stamina_exhausted)
        self.assertEqual(player.stamina_delay, 0.0)

    def test_sprinting_never_drains_stamina(self):
        game = make_viewer_game(seed=11)
        player = game.player
        player.moving = True
        for _ in range(120):
            player.tick_stamina(0.25, sprinting=True)
            game.viewer.enforce()
        self.assertEqual(player.stamina, float(player.max_stamina))
        self.assertFalse(player.stamina_exhausted)
        self.assertTrue(player.sprinting)
        self.assertGreater(player.speed_multiplier, 1.0)


class TestViewerDamageImmunity(unittest.TestCase):
    def test_direct_and_engine_damage_are_swallowed(self):
        game = make_viewer_game(seed=11)
        player = game.player
        hp = player.hp
        self.assertEqual(player.take_damage(9999), 0)
        self.assertEqual(game.engine.apply_damage(
            player, 9999, "physical", None), 0)
        self.assertEqual(player.hp, hp)
        self.assertTrue(player.alive)
        self.assertEqual(game.state, "playing")

    def test_grim_trap_instant_death_branch_is_swallowed(self):
        game = make_viewer_game(seed=11)
        player = game.player
        hp = player.hp
        data = TRAP_TYPES["grim"]
        trap = Trap(player.x, player.y, data.key, data.name, data.dice,
                    data.save_dc, data.damage_type, data.status_key,
                    effect=data.effect)
        old_roller, old_rng = game.engine.roller, game.engine.rng
        game.engine.roller = _AlwaysFailRoller()
        game.engine.rng = _AlwaysProcRng()
        try:
            game.engine.trigger_trap(trap)
        finally:
            game.engine.roller = old_roller
            game.engine.rng = old_rng
        self.assertEqual(player.hp, hp)
        self.assertTrue(player.alive)
        self.assertFalse(game.engine.player_dead)
        self.assertEqual(game.state, "playing")
        self.assertFalse(trap.armed)

    def test_chasm_is_walkable_without_a_jump_popup(self):
        game = make_viewer_game(seed=4242, depth=1)
        viewer = game.viewer
        edge = None
        for floor in (1, 2, 6, 11, 12, 16, 21):
            viewer.change_floor(floor)
            edge = find_chasm_edge(game.level)
            if edge is not None:
                break
        self.assertIsNotNone(edge, "no chasm edge found on test floors")
        (fx, fy), (cx, cy) = edge
        level = game.level
        player = game.player
        player.x, player.y = (fx + 0.5) * TILE, (fy + 0.5) * TILE
        hp = player.hp
        self.assertTrue(player.can_move_to(
            level, (cx + 0.5) * TILE, (cy + 0.5) * TILE))
        dx, dy = cx - fx, cy - fy
        moved = False
        for _ in range(30):
            moved = player.move(level, dx, dy, 0.1) or moved
            if level.tile_at_px(player.x, player.y) == CHASM:
                break
        self.assertTrue(moved)
        self.assertEqual(level.tile_at_px(player.x, player.y), CHASM)
        game._request_chasm_jump()
        self.assertIsNone(game.popup)
        self.assertFalse(game.paused)
        self.assertEqual(player.hp, hp)
        self.assertTrue(player.alive)

    def test_chasm_fall_damage_is_swallowed(self):
        game = make_viewer_game(seed=4242, depth=12)
        player = game.player
        hp = player.hp
        self.assertTrue(game._jump_into_chasm())
        self.assertEqual(player.hp, hp)
        self.assertTrue(player.alive)
        self.assertEqual(game.state, "playing")
        self.assertTrue(player.viewer_invulnerable)
        self.assertEqual(player.hp, player.max_hp)


class TestViewerStairsAndJumps(unittest.TestCase):
    def test_stairs_move_between_floors_without_locks(self):
        game = make_viewer_game(seed=4242, depth=1)
        viewer = game.viewer
        # The surface gate is a no-op in the viewer: the run never ends.
        game._use_stairs("up")
        self.assertEqual(game.floor, 1)
        self.assertEqual(game.state, "playing")
        # Boss floors are not locked in the viewer.
        viewer.change_floor(5)
        game._use_stairs("down")
        self.assertEqual(game.floor, 6)
        viewer.change_floor(26)
        game._use_stairs("down")
        self.assertEqual(game.floor, 26)
        self.assertTrue(game.player.viewer_invulnerable)

    def test_standing_on_the_down_stairs_descends(self):
        game = make_viewer_game(seed=4242, depth=3)
        game._transition_cooldown = 0.0
        sx, sy = game.level.stairs
        game.player.x, game.player.y = sx, sy
        game._check_transition()
        self.assertEqual(game.floor, 4)

    def test_viewer_floor_jump_keys(self):
        game = make_viewer_game(seed=4242, depth=5)
        viewer = game.viewer
        viewer.handle_key(pygame.K_RIGHTBRACKET)
        self.assertEqual(game.floor, 6)
        viewer.handle_key(pygame.K_LEFTBRACKET)
        self.assertEqual(game.floor, 5)
        viewer.handle_key(pygame.K_HOME)
        self.assertEqual(game.floor, 1)
        viewer.handle_key(pygame.K_END)
        self.assertEqual(game.floor, 26)
        # Direct jump: J + number + Enter.
        viewer.handle_key(pygame.K_j)
        viewer.handle_key(pygame.K_1, "1")
        viewer.handle_key(pygame.K_5, "5")
        viewer.handle_key(pygame.K_RETURN)
        self.assertEqual(game.floor, 15)
        self.assertTrue(game.player.viewer_invulnerable)
        self.assertEqual(game.player.stamina, float(game.player.max_stamina))
        # Cancelling the numeric input keeps the current floor.
        viewer.handle_key(pygame.K_j)
        viewer.handle_key(pygame.K_9, "9")
        viewer.handle_key(pygame.K_ESCAPE)
        self.assertEqual(game.floor, 15)

    def test_game_key_routes_jump_input_to_the_viewer(self):
        game = make_viewer_game(seed=4242, depth=2)
        game._on_key(pygame.K_j)
        game._on_key(pygame.K_2, "2")
        game._on_key(pygame.K_0, "0")
        game._on_key(pygame.K_RETURN)
        self.assertEqual(game.floor, 20)
        self.assertTrue(game.player.viewer_invulnerable)


if __name__ == "__main__":
    unittest.main()
