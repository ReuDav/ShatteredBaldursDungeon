"""Libraries stay cheap, memory lies in the dark, grass keeps off water and carpets."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.core.dungeon_generator import DungeonGenerator
from game.core.world import FLOOR, WALL, WATER
from game.game import Game
from game.render3d import renderer3d
from game.render3d.scenery_props import bookshelf


class TestTheFloors(unittest.TestCase):
    def test_no_grass_on_water_or_carpets_and_most_rooms_are_dry(self):
        wet = rooms = 0
        for floor in (2, 3, 8, 12, 16, 17, 18, 19, 22):
            for seed in (1, 15, 22):
                level = DungeonGenerator(seed).generate(floor)
                for veg in level.vegetation:
                    self.assertEqual(level.tile(veg.tx, veg.ty), FLOOR)
                    self.assertNotIn((veg.tx, veg.ty), level.carpets)
                for room in level.rooms:
                    cells = [level.tile(x, y) for y in range(room.y, room.y + room.h)
                             for x in range(room.x, room.x + room.w)]
                    pool = cells.count(WATER)
                    rooms += 1
                    wet += pool > 0.25 * (pool + cells.count(FLOOR))
        self.assertLess(wet / rooms, 0.12)


class TestThePicture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = game = Game(seed=22)
        game.start_new_game("harcos", seed=22)
        game.load_floor(18, intro=False)
        game.transition = game.cutscene = None
        game.mode = "playing"
        game.update(1 / 60)
        game.draw()

    @classmethod
    def tearDownClass(cls):
        cls.game.audio.shutdown()

    def test_a_shelf_is_light_and_lighter_from_afar(self):
        for variant in (1, 2, 3):
            self.assertLessEqual(len(bookshelf(variant, "normal", 0).faces), 40)
        world, level = renderer3d.Renderer3D, self.game.level
        buckets = self.game.renderer._static_faces_by_tile
        shelf = next(s for s in level.bookshelves if level.tile(s.tx, s.ty) == WALL)
        tile = (shelf.tx, shelf.ty)
        near = [f for f in buckets[tile] if f.kind == "bookshelf"]
        far = [f for f in world._coarse_faces(buckets[tile], tile) if f.kind == "bookshelf"]
        self.assertLess(len(far), len(near) / 2)
        # The masonry behind the books is never drawn.
        side = (round(shelf.ox), round(shelf.oy))
        self.assertFalse([f for f in world._uncovered(buckets[tile]) if f.kind == "wall"
                          and (round(f.normal[0]), round(f.normal[1])) == side])

    def test_no_stone_and_no_green_on_a_carpet(self):
        level, buckets = self.game.level, self.game.renderer._static_faces_by_tile
        self.assertTrue(level.carpets)
        for tile in level.carpets:
            kinds = {face.kind for face in renderer3d.Renderer3D._uncovered(buckets[tile])}
            self.assertIn("carpet", kinds)
            self.assertFalse(kinds & {"floor", "grass", "plant"}, tile)

    def test_out_of_sight_is_four_fifths_dark_but_not_black(self):
        game, level = self.game, self.game.level
        level.explored.update((x, y) for x in range(level.w) for y in range(level.h))
        level.explored_version += 1
        game.draw()
        renderer, view = game.renderer, game.renderer._np_view
        active = renderer._frame_active_tiles
        self.assertLessEqual(set(level.visible), active)
        order = renderer._np_proj["order"]
        muted = view["MUTE"][order]
        self.assertTrue(muted.any() and (~muted).any())
        shown = [((c >> 16) + (c >> 8 & 255) + (c & 255)) / 3 for c in renderer._np_proj["colors"]]
        dark = [value for value, veiled in zip(shown, muted) if veiled]
        self.assertLessEqual(max(dark), 255 * (1 - renderer3d.DARKNESS) + 1)
        self.assertGreater(sum(dark) / len(dark), 5)
        self.assertAlmostEqual(renderer3d.DARKNESS, 0.80)


if __name__ == "__main__":
    unittest.main()
