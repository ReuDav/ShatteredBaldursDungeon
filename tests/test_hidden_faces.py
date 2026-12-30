"""What the renderer leaves out must not be missed in the picture."""

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np
import pygame

from game.config import TILE
from game.data.traps import TRAP_TYPES, trap_color
from game.game import Game
from game.render3d.geometry import box, ring
from game.render3d.renderer3d import _hidden_backs, _mesh_arrays, build_model
from game.ui import living_portrait as LP


def hidden(mesh):
    verts, corners, counts, normals, centers, *_rest = _mesh_arrays(mesh)
    return _hidden_backs(verts, corners, counts, normals, centers)


class TestHiddenBacks(unittest.TestCase):
    def test_a_box_hides_its_backs_and_a_flat_ring_does_not(self):
        self.assertTrue(hidden(box(1, 1, 1, (9, 9, 9))).all())
        self.assertFalse(hidden(ring(0.4, 0.1, (9, 9, 9), z0=0.1)).any())

    def test_a_box_open_on_one_side_shows_its_inside(self):
        mesh = box(1, 1, 1, (9, 9, 9))
        side = next(i for i, face in enumerate(mesh.faces)
                    if len({mesh.vertices[v][0] for v in face.indices}) == 1)
        del mesh.faces[side]
        self.assertFalse(hidden(mesh).any())

    def test_every_trap_has_something_to_leave_out(self):
        for key in TRAP_TYPES:
            share = hidden(build_model(f"trap_{key}", trap_color(key))).mean()
            self.assertGreater(share, 0.2, key)
            self.assertLess(share, 1.0, key)


class TestSamePicture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = cls.game = Game(seed=11)
        game.audio.muted = True
        game.start_new_game("harcos", seed=11)
        game.cutscene = None
        game.update(1 / 60)
        game.draw()
        cls.world = game.renderer

    def paint(self, traps, everything):
        world, faces = self.world, []
        original = type(world)._add_solid
        if everything:
            def solid(*args, **more):
                return original(world, *args, **{**more, "cull": False})
            world._add_solid = solid
        try:
            world._trap_cache = None
            world._paint_traps(faces, [(trap, 1.0, 1.0, 0.25) for trap in traps],
                               len(traps), [], (0, 0, 0))
        finally:
            world.__dict__.pop("_add_solid", None)
        faces.sort(key=lambda face: face[0], reverse=True)
        return faces

    @staticmethod
    def picture(faces, box_):
        surface = pygame.Surface(box_.size)
        for _depth, points, color in faces:
            pygame.draw.polygon(surface, color,
                                [(x - box_.x, y - box_.y) for x, y in points])
        return pygame.surfarray.array3d(surface).astype(int)

    def test_traps_look_the_same_with_far_fewer_faces(self):
        hero, camera = self.game.player, self.world.camera
        before = after = 0
        for key in TRAP_TYPES:
            trap = SimpleNamespace(x=hero.x + TILE * 0.7, y=hero.y + TILE * 0.3, key=key)
            for yaw in (0.3, 2.4, 4.5):
                camera.yaw = yaw
                camera._ensure()
                full, fewer = self.paint([trap], True), self.paint([trap], False)
                xs = [x for _d, points, _c in full for x, _y in points]
                ys = [y for _d, points, _c in full for _x, y in points]
                area = pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1,
                                   max(ys) - min(ys) + 1)
                a, b = self.picture(full, area), self.picture(fewer, area)
                changed = (np.abs(a - b).max(axis=2) > 24).sum()
                self.assertLess(changed, 0.05 * (a.max(axis=2) > 0).sum(), (key, yaw))
                before, after = before + len(full), after + len(fewer)
        self.assertLess(after, 0.8 * before)

    def test_remembered_traps_are_dark_next_to_bright_ones(self):
        hero = self.game.player
        traps = [SimpleNamespace(x=hero.x + TILE * side, y=hero.y, key="burning")
                 for side in (-0.6, 0.6)]
        shown = [(trap, 1.0, 1.0, 0.25) for trap in traps]
        light = {}
        for in_sight in (2, 1, 0):
            self.world._trap_cache = None
            faces = []
            self.world._paint_traps(faces, shown, in_sight, [], (0, 0, 0))
            light[in_sight] = sum(sum(color) for _d, _p, color in faces)
        self.assertLess(light[0], 0.5 * light[2])
        self.assertTrue(light[0] < light[1] < light[2])


class TestTurnedHead(unittest.TestCase):
    def test_rows_slide_and_the_border_fills_the_gap(self):
        look = LP.LOOKS["harcos"]
        image = np.arange(LP.H * LP.W * 3, dtype=np.float32).reshape(LP.H, LP.W, 3)
        mask = np.zeros((LP.H, LP.W), dtype=bool)
        mask[:, 20:60] = True
        out, cover = LP._shift(image, mask, 2, 0, look)
        np.testing.assert_array_equal(out[0, 2:], image[0, :-2])
        np.testing.assert_array_equal(out[0, :2], image[0, [0, 0]])
        self.assertTrue(cover[0, 22:62].all() and cover[0].sum() == 40)
        np.testing.assert_array_equal(out[-1], image[-1])       # the chest stays


if __name__ == "__main__":
    unittest.main()
