"""Region covers between floors: stairs, falls, loading, story and input."""
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.data.zones import ZONES
from game.game import Game
from game.ui import floor_transition as ft


class TestCovers(unittest.TestCase):
    def setUp(self):
        pygame.init()
        ft._covers.clear()

    def test_every_region_has_its_own_picture_and_story(self):
        looks = {}
        for zone in ZONES:
            cover = ft.region_cover(zone.key, (640, 360))
            self.assertIsNotNone(cover, zone.key)
            self.assertGreaterEqual(cover.get_width(), 640)
            self.assertGreaterEqual(cover.get_height(), 360)
            looks[zone.key] = tuple(pygame.transform.average_color(cover)[:3])
        self.assertEqual(len(set(looks.values())), 5)
        self.assertEqual(set(ft.STORIES), {z.key for z in ZONES} - {"final"})

    def test_cover_fills_odd_windows(self):
        for size in ((1280, 720), (1280, 960), (1720, 720)):
            for mode in ("descend", "ascend", "fall", "load"):
                step = ft.FloorTransition(mode, "caves", "Barlangok", 12)
                canvas = pygame.Surface(size)
                while not step.done:
                    canvas.fill((255, 0, 255))
                    step.draw(canvas)
                    if step.phase == "hold":
                        for spot in ((0, 0), (size[0] - 1, 0), (0, size[1] // 2),
                                     (size[0] - 1, size[1] - 1)):
                            self.assertNotEqual(canvas.get_at(spot)[:3], (255, 0, 255))
                    step.update(0.05)
                    if step.age > 10:
                        self.fail("the cover never ends")

    def test_down_sinks_up_rises_and_falls_go_down(self):
        def travel(mode):
            step = ft.FloorTransition(mode, "caves", "x", 12)
            first = step._offset(100)
            for _ in range(20):
                step.update(0.05)
            return step._offset(100) - first
        self.assertGreater(travel("descend"), 20)
        self.assertLess(travel("ascend"), -20)
        self.assertGreater(travel("fall"), 20)

    def test_a_long_frame_does_not_skip_the_picture(self):
        step = ft.FloorTransition("descend", "caves", "x", 12)
        step.update(3.0)
        self.assertEqual(step.phase, "in")

    def test_paces(self):
        spans = [ft.FloorTransition("descend", "caves", "x", 12, pace=p).span
                 for p in ("fast", "normal", "region")]
        self.assertEqual(spans, sorted(spans))
        self.assertLess(spans[-1], 2.5)


class TestInGame(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=99)
        self.addCleanup(self.game.audio.shutdown)
        self.game.start_new_game("harcos", seed=99)
        self.assertIsNone(self.game.transition)     # not a running game yet
        self.game.show_covers = True
        self.game.draw()

    def finish(self):
        for _ in range(200):
            if self.game.transition is None:
                return
            if self.game.transition.story:
                self.game.transition.press()
            self.game.update(0.05)
            self.game.draw()
        self.fail("transition did not end")

    def take_stairs(self):
        game = self.game
        game._transition_cooldown = 0.0
        game.player.x, game.player.y = game.level.stairs
        game._check_transition()

    def test_stairs_down_and_up(self):
        game = self.game
        self.take_stairs()
        self.assertEqual(game.floor, 2)
        self.assertEqual((game.transition.mode, game.transition.zone_key),
                         ("descend", "sewers"))
        self.assertIsNone(game.transition.story)
        self.assertTrue(game.modal_active())
        spot = (game.player.x, game.player.y)
        elapsed = game.elapsed
        game.update(0.05)
        self.assertEqual((game.player.x, game.player.y, game.elapsed), (*spot, elapsed))
        self.finish()
        self.assertFalse(game.modal_active())
        game._use_stairs("up")
        self.assertEqual((game.floor, game.transition.mode), (1, "ascend"))
        fast = game.transition.hold
        self.finish()
        self.take_stairs()                          # known floor: quicker
        self.assertEqual(game.transition.hold, fast)

    def test_new_region_tells_its_story_once(self):
        game = self.game
        game.load_floor(10)
        game.floor_states.pop(11, None)
        game.level.boss = None
        self.take_stairs()
        self.assertEqual((game.floor, game.transition.zone_key), (11, "caves"))
        self.assertTrue(game.transition.story)
        for _ in range(120):                        # it waits for the player
            game.update(0.05)
        self.assertIsNotNone(game.transition)
        game.draw()
        self.assertGreater(game.transition.button.width, 50)
        self.finish()
        game.load_floor(10)
        self.take_stairs()
        self.assertIsNone(game.transition.story)

    def test_falling_has_its_own_cover_and_shakes_on_landing(self):
        game = self.game
        self.assertTrue(game._jump_into_chasm())
        self.assertEqual((game.floor, game.transition.mode), (2, "fall"))
        self.assertGreater(game.engine.shake_timer, 0.5)
        game.draw()
        self.finish()

    def test_keys_and_clicks_only_move_the_cover_on(self):
        game = self.game
        self.take_stairs()
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE,
                                             unicode=""))
        game.handle_events()
        self.assertEqual(game.transition.phase, "in")
        while game.transition.phase == "in":
            game.update(0.05)
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                             pos=(600, 300)))
        game.handle_events()
        self.assertEqual(game.transition.phase, "out")
        self.assertFalse(game.show_menu)
        self.assertIsNone(game.move_marker)

    def test_dm300_exit_hands_over_to_the_city_cover(self):
        game = self.game
        game.load_floor(15)
        game._begin_descent_cutscene(16)
        for _ in range(40):
            game.update(0.05)
            if game.transition is not None:
                break
        self.assertEqual((game.floor, game.transition.zone_key), (16, "dwarven"))
        self.assertTrue(game.transition.story)
        self.finish()
        for _ in range(40):
            game.update(0.05)
        self.assertIsNone(game.cutscene)

    def test_the_real_loop_turns_covers_on(self):
        game = self.game
        game.show_covers = False
        pygame.event.clear()
        game.run(max_frames=1)
        self.assertTrue(game.show_covers)

    def test_main_menu_clears_it(self):
        self.take_stairs()
        self.game.to_main_menu()
        self.assertIsNone(self.game.transition)


if __name__ == "__main__":
    unittest.main()
