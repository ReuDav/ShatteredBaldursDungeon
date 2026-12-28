"""Flat ground never hides what stands on it, and shadows follow the ground."""
from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL, WATER  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import renderer3d as R  # noqa: E402


class TestGroundPaintOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = cls.game = Game(seed=7)
        game.start_new_game("harcos", seed=7)
        game.load_floor(5, intro=False)
        game.cutscene = None
        boss, player = game.level.boss, game.player
        player.x, player.y = game.level.snap_to_floor(
            boss.x, boss.y + 3 * TILE, 11)
        game.level.update_fov(player.x, player.y, force=True)
        game.renderer.camera.snap_to_target(player.x / TILE, player.y / TILE)
        game.draw()

    @classmethod
    def tearDownClass(cls):
        cls.game.audio.shutdown()

    def _shadows(self):
        faces, renderer = [], self.game.renderer
        renderer._frame_groups = []
        renderer._add_shadows(faces, self.game.level, self.game.player)
        return faces

    def test_ground_is_painted_before_everything_that_stands_on_it(self):
        static = self.game.renderer._np_proj
        view = self.game.renderer._np_view
        ground, standing = [], []
        for rank, face in zip(static["depths"], static["order_list"]):
            if face >= view.get("UNDER", 1 << 30):
                continue
            flat = R.is_ground_face(view["NRM"][face], view["CEN"][face])
            (ground if flat else standing).append(rank)
        self.assertTrue(ground and standing)
        shadows = [face[0] for face in self._shadows()]
        self.assertGreater(min(ground), max(shadows))
        self.assertGreater(min(shadows), max(standing))

    def test_shadow_takes_a_darker_tone_of_its_own_tile(self):
        renderer, level = self.game.renderer, self.game.level
        tones = {}
        for tile in level.visible:
            tones.setdefault(level.tile(*tile), renderer._ground_color(tile))
        self.assertNotEqual(tones[WATER], tones[FLOOR])
        self.assertGreater(tones[WATER][2], tones[WATER][0])

    def test_no_shadow_on_walls_or_over_a_chasm(self):
        level, player = self.game.level, self.game.player
        entities, tiles = list(level.entities), level.tiles
        try:
            level.entities[:] = [player]
            self.assertTrue(self._shadows())
            tx, ty = int(player.x // TILE), int(player.y // TILE)
            for kind in (CHASM, WALL):
                level.tiles = [list(row) for row in tiles]
                for oy in range(-1, 3):
                    for ox in range(-1, 3):
                        level.tiles[ty + oy][tx + ox] = kind
                self.assertEqual(self._shadows(), [])
        finally:
            level.tiles = tiles
            level.entities[:] = entities

    def test_clipping_keeps_the_part_on_the_tile(self):
        square = [(0.5, 0.5, 0.0), (1.5, 0.5, 0.0), (1.5, 1.5, 0.0), (0.5, 1.5, 0.0)]
        part = R.Renderer3D._clip_to_tile(square, 1, 1)
        self.assertEqual({point[:2] for point in part},
                         {(1.0, 1.0), (1.5, 1.0), (1.5, 1.5), (1.0, 1.5)})
        self.assertEqual(R.Renderer3D._clip_to_tile(square, 4, 4), [])


if __name__ == "__main__":
    unittest.main()
