"""One-handed weapons sit in the palm; thrown ones fly as themselves."""

import math
import os
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import renderer3d as r3  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d.models import two_handed_grip_delta  # noqa: E402

ONE_HANDED = [key for key in WEAPONS if two_handed_grip_delta(key) is None
              and wp.weapon_family(key) != "whip"]


class TestPalm(unittest.TestCase):
    def test_arm_ends_exactly_at_the_weapon_in_every_phase(self):
        for key in ONE_HANDED:
            family = wp.weapon_family(key)
            for progress in (None, 0.0, 0.2, 0.45, 0.55, 0.7, 0.9, 1.0):
                pose = (None if progress is None
                        else wp.attack_pose(family, progress, 0.55))
                _basis, palm, (pitch, roll, stretch), _left = \
                    r3.one_handed_weapon_pose(key, 0.2, pose)
                self.assertAlmostEqual(stretch, 1.0, places=6)
                reach = 0.36 if family == "fist" else r3.ARM_LENGTH
                forward = reach * math.sin(pitch)
                hand = (0.235 - forward * math.sin(roll),
                        -0.01 + forward * math.cos(roll),
                        0.84 - reach * math.cos(pitch))
                for actual, expected in zip(hand, palm):
                    self.assertAlmostEqual(actual, expected, places=6, msg=key)

    def test_strike_reaches_in_front_of_the_hero(self):
        for key in ONE_HANDED:
            pose = wp.attack_pose(wp.weapon_family(key), 0.549, 0.55)
            _basis, palm, _right, _left = r3.one_handed_weapon_pose(key, 0.0, pose)
            self.assertLess(palm[1], -0.25, key)


class TestFlight(unittest.TestCase):
    def test_styles(self):
        for key, style in (("javelin", "point"), ("dart", "point"),
                           ("item_dart", "point"), ("shuriken", "spin"),
                           ("boomerang+2", "spin"), ("tomahawk", "tumble"),
                           ("item_sling_stone", "tumble")):
            self.assertEqual(wp.flight_style(key), style, key)

    def test_thrown_weapons_are_drawn_as_models_without_circles(self):
        game = Game(seed=7)
        game.start_new_game("harcos", seed=7)
        renderer, player = game.renderer, game.player
        renderer.camera.snap_to(player.x / TILE, player.y / TILE)
        renderer.camera._ensure()
        surface = pygame.Surface((1280, 720))
        for key in wp._FAMILY_MEMBERS["thrown"] + ("javelin", "tomahawk"):
            shot = SimpleNamespace(model_key=key, ammo_key=None, vx=200.0,
                                   vy=90.0, color=(200, 200, 200),
                                   x=player.x, y=player.y)
            with mock.patch.object(r3.pygame.draw, "circle") as circle, \
                    mock.patch.object(r3.pygame.draw, "polygon") as polygon:
                renderer._draw_thrown_weapon(surface, shot)
            circle.assert_not_called()
            self.assertGreater(polygon.call_count, 6, key)


if __name__ == "__main__":
    unittest.main()
