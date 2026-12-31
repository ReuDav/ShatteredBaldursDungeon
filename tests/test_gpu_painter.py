"""The graphics card is an extra: the picture must never depend on it."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np
import pygame

from game.game import Game
from game.render3d.gpu_painter import GpuPainter, fan_rows, merge
from game.render3d.load_guard import BUSY, EASY, LEVELS, LoadGuard


class BrokenCard:
    """Takes every frame and always fails."""
    settled, wanted, tries = True, True, 0

    def paint(self, *_args):
        self.tries += 1
        return False

    def note(self, *_args):
        pass

    def close(self):
        pass


class TestArrays(unittest.TestCase):
    def test_fans_cover_every_corner(self):
        screen = np.array([(0, 0), (4, 0), (6, 3), (4, 6), (0, 6), (-2, 3)])
        rows = np.array([(0, 1, 2, 3, 4, 5), (0, 1, 3, 3, 3, 3)])
        quads, owner = fan_rows(screen, rows, np.array([6, 3]))

        def area(quad):
            x, y = quad[:, 0], quad[:, 1]
            return abs((x * np.roll(y, -1) - y * np.roll(x, -1)).sum()) / 2
        whole = area(screen.astype(float))
        self.assertAlmostEqual(sum(area(q) for q, o in zip(quads, owner) if o == 0), whole)
        self.assertEqual(int((owner == 1).sum()), 1)

    def test_merge_goes_from_far_to_near(self):
        xs = np.zeros(8)
        static = {"flat": (xs, xs), "long": {}, "colors": [1, 2], "rank": np.array([9.0, 3.0])}
        faces = [(5.0, [(0, 0), (1, 0), (1, 1)], (0, 0, 7))]
        solids = [(np.array([3.0, 11.0]), np.zeros((2, 4, 2), np.float32), np.array([8, 9]))]
        self.assertEqual(merge(static, faces, solids)[1].tolist(), [9, 1, 7, 2, 8])


class TestFallback(unittest.TestCase):
    def test_no_card_without_a_screen(self):
        self.assertIsNone(GpuPainter.create())

    def test_a_failing_card_leaves_the_picture_alone(self):
        game = Game(seed=11)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=11)
        game.load_floor(8, intro=False)
        game.transition = game.popup = game.cutscene = None
        renderer, pictures = game.renderer, []
        game.update(1 / 60)
        for card in (None, BrokenCard()):
            renderer.gpu = card
            renderer._static_proj_key = None
            renderer.draw(game.canvas, game.level, game.engine, game.player)
            pictures.append(pygame.surfarray.array3d(game.canvas).astype(int))
        self.assertEqual(renderer.gpu.tries, 1)
        off = (np.abs(pictures[0] - pictures[1]).sum(axis=2) > 60).mean()
        self.assertLess(off, 0.01)


class TestLoadGuard(unittest.TestCase):
    def test_it_saves_under_load_and_gives_back(self):
        guard = LoadGuard()
        for _ in range(400):
            guard.note(BUSY + 6)
        self.assertEqual(guard.level, len(LEVELS) - 1)
        for _ in range(2000):
            guard.note(EASY - 3)
        self.assertEqual(guard.level, 0)

    def test_one_hitch_changes_nothing(self):
        guard = LoadGuard()
        for index in range(200):
            guard.note(400 if index == 50 else 9)
        self.assertEqual(guard.level, 0)


if __name__ == "__main__":
    unittest.main()
