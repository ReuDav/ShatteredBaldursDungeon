"""Goo's black body, 1.25 s regeneration and pump-up attack.

Also guards the creature-model coverage: every bestiary sprite and every boss
must own a dedicated mesh instead of the generic humanoid fallback.
"""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()

from game.bosses.goo import Goo  # noqa: E402
from game.data.bestiary import TEMPLATES  # noqa: E402
from game.render3d import models  # noqa: E402
from game.render3d.geometry import Mesh  # noqa: E402
from game.render3d.models import build_model  # noqa: E402
from tests.test_bosses import FakeEngine  # noqa: E402


def goo_faces():
    return list(build_model("goo", (26, 25, 30)).faces)


class TestGooLook(unittest.TestCase):
    def test_body_is_black_and_not_green(self):
        goo = Goo(100, 100)
        red, green, blue = goo.color
        self.assertLess(max(red, green, blue), 60)
        self.assertLess(green, 40)
        self.assertTrue(goo.body_alpha < 255)

    def test_the_body_stands_above_the_floor_and_water(self):
        # The blob must not sink into the floor/water: its anchor is the
        # surface height plus a positive base clearance.
        goo = Goo(100, 100)
        self.assertEqual(goo.body_sink, 0.0)
        self.assertGreater(goo.base_clearance, 0.0)
        self.assertGreaterEqual(goo.ground_anchor_z(), goo.base_clearance)

    def test_model_palette_holds_no_green(self):
        for face in goo_faces():
            red, green, blue = face.color
            with self.subTest(color=face.color):
                self.assertFalse(green > red + 20 and green > blue + 20)


class TestGooRegen(unittest.TestCase):
    def test_interval_constant(self):
        self.assertEqual(Goo.GOO_REGEN_INTERVAL_SEC, 1.0)
        self.assertEqual((Goo.HEAL, Goo.HEAL_ALONE), (1, 2))

    def test_one_step_per_interval_not_per_frame(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        goo.hp = 50
        engine.level.water = True
        for _ in range(19):          # 19 * 0.05 s = 0.95 s
            goo.update_boss(0.05, engine)
        self.assertEqual(goo.hp, 50)
        goo.update_boss(0.06, engine)
        self.assertEqual(goo.hp, 51)
        goo.update_boss(0.05, engine)
        self.assertEqual(goo.hp, 51)

    def test_leaving_the_water_drops_the_timer(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        goo.hp = 50
        engine.level.water = True
        goo.update_boss(0.8, engine)
        engine.level.water = False
        goo.update_boss(0.1, engine)
        self.assertEqual(goo.hp, 50)
        engine.level.water = True
        goo.update_boss(0.8, engine)
        self.assertEqual(goo.hp, 50, "the half-filled timer must not carry over")
        goo.update_boss(0.3, engine)
        self.assertEqual(goo.hp, 51)


class TestGooPumpUp(unittest.TestCase):
    def _pumping(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        engine.level.entities.append(goo)
        goo.slam_timer = 0.0
        goo.update_boss(0.01, engine)
        return engine, goo

    def test_pump_up_swells_and_warns(self):
        engine, goo = self._pumping()
        self.assertTrue(goo.pumping)
        self.assertEqual(len(engine.circles), 1)
        circle = engine.circles[0]
        self.assertAlmostEqual(circle.radius, 2.0)
        self.assertAlmostEqual(circle.delay, Goo.PUMP_CHARGE_SEC)
        self.assertGreater(circle.dice.sides, 6)
        self.assertTrue(any("felfújja" in entry.text for entry in engine.log.entries))
        before = goo.pump_charge
        goo.update_boss(0.4, engine)
        self.assertGreater(goo.pump_charge, before)
        mesh, _scale = models.model_for_entity(goo)
        self.assertIsInstance(mesh, Mesh)

    def test_leaving_the_zone_cancels_the_slam(self):
        engine, goo = self._pumping()
        engine.player.x += 32 * 6
        goo.update_boss(0.2, engine)
        self.assertFalse(goo.pumping)
        self.assertEqual(engine.circles, [])
        self.assertEqual(goo.pump_charge, 0.0)

    def test_pump_up_completes_and_defuses(self):
        engine, goo = self._pumping()
        for _ in range(40):
            goo.update_boss(0.05, engine)
            if not goo.pumping:
                break
        self.assertFalse(goo.pumping)
        self.assertEqual(goo.pump_charge, 0.0)
        self.assertGreater(goo.slam_timer, 0.0)


class TestCreatureModelCoverage(unittest.TestCase):
    def test_every_bestiary_sprite_has_its_own_builder(self):
        for key, template in TEMPLATES.items():
            with self.subTest(monster=key):
                builder = models._BUILDERS.get(template.sprite)
                self.assertIsNotNone(builder, template.sprite)
                self.assertIsNot(builder, models._build_humanoid)

    def test_bosses_and_npcs_have_models(self):
        for sprite in ("goo", "tengu", "dm300", "dwarf_king", "yog",
                       "fist_burning", "fist_soiled", "fist_rotting",
                       "fist_rusted", "fist_bright", "fist_dark",
                       "shopkeeper", "pylon", "crawler", "cultist", "evoker",
                       "spider", "skeleton", "bat", "demon", "hellhound"):
            with self.subTest(sprite=sprite):
                mesh = build_model(sprite)
                self.assertGreater(len(mesh.vertices), 30)

    def test_creatures_are_multi_part(self):
        """No creature may be a single box: separate head, body and limbs."""
        for sprite in ("rat", "crawler", "bat", "spider", "skeleton", "goo",
                       "golem", "cultist", "evoker", "shopkeeper"):
            with self.subTest(sprite=sprite):
                self.assertGreater(len(build_model(sprite).faces), 12)


if __name__ == "__main__":
    unittest.main()
