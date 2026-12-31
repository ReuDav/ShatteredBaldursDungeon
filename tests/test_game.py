"""Headless game-loop tests (SDL dummy video driver)."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.game import Game  # noqa: E402


class TestGameLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=123)

    def setUp(self):
        self.game.new_game(123)
        # Input tests assert the shipped default bindings; a developer's own
        # rebinds in settings.json must not leak into the suite.
        self.game.keybinds.reset()

    def test_pause_freezes_elapsed_time(self):
        game = self.game
        game.paused = True
        before = game.elapsed
        hp = game.player.hp
        game.update(1.0)
        self.assertEqual(game.elapsed, before)
        self.assertEqual(game.player.hp, hp)

    def test_update_advances_when_running(self):
        game = self.game
        game.paused = False
        game.show_inventory = False
        game.show_help = False
        before = game.elapsed
        game.update(0.05)
        self.assertGreater(game.elapsed, before)

    def test_draw_and_present_do_not_crash(self):
        self.game.draw()
        self.game.present()
        self.assertIsNotNone(self.game.renderer.camera.target)

    def test_debug_floor_jumps(self):
        game = self.game
        game.debug = True
        game._on_key(pygame.K_F6)
        self.assertEqual(game.floor, 5)
        self.assertIsNotNone(game.level.boss)
        self.assertTrue(game.level.exit_locked)

        game._on_key(pygame.K_F10)
        self.assertEqual(game.floor, 26)
        self.assertEqual(game.level.boss.boss_key, "yog_dzewa")

        game._on_key(pygame.K_F5)
        self.assertEqual(game.floor, 1)

    def test_pause_queues_orders_and_resumes(self):
        game = self.game
        game._on_key(pygame.K_SPACE)
        self.assertTrue(game.paused)
        game._use_slot(next(iter(game.player.abilities)))
        self.assertEqual(len(game.queued_orders), 1)
        game._on_key(pygame.K_SPACE)
        self.assertFalse(game.paused)
        self.assertEqual(len(game.queued_orders), 0)

    def test_pause_key_can_be_rebound_and_moves_with_the_binding(self):
        game = self.game
        self.assertEqual(game.keybinds.key("pause"), pygame.K_SPACE)
        self.assertTrue(game.keybinds.assign("pause", pygame.K_p))
        game._on_key(pygame.K_SPACE)
        self.assertFalse(game.paused)
        game._on_key(pygame.K_p)
        self.assertTrue(game.paused)
        game._on_key(pygame.K_p)
        self.assertFalse(game.paused)

    def test_floor_transition_unlocks_after_boss(self):
        game = self.game
        game.load_floor(5)
        boss = game.level.boss
        boss.alive = False
        game.level.unlock_exit()
        game.player.x, game.player.y = game.level.stairs
        game.update(0.02)
        self.assertEqual(game.floor, 6)

    def test_no_key_swaps_the_weapon(self):
        """One careless key could put a cursed blade into the hand."""
        game = self.game
        first = game.player.weapon_key
        game._on_key(pygame.K_q)
        self.assertEqual(game.player.weapon_key, first)


if __name__ == "__main__":
    unittest.main()
