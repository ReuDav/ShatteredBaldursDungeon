"""Tests for the procedural 3D meshes, camera and world renderer."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d.camera import Camera3D  # noqa: E402
from game.render3d.geometry import box, sphere  # noqa: E402
from game.render3d.models import build_model, model_for_entity  # noqa: E402
from game.render3d.renderer3d import (  # noqa: E402
    hero_pose, hero_yaw, play_weapon_attack_anim,
)
from game.data.items import weapon_category  # noqa: E402


class TestMeshes(unittest.TestCase):
    def test_box_has_faces_and_vertices(self):
        mesh = box(1.0, 1.0, 1.0, (120, 100, 80))
        self.assertEqual(len(mesh.vertices), 8)
        self.assertGreaterEqual(len(mesh.faces), 5)
        self.assertGreater(mesh.bounds()[2], 0.9)

    def test_sphere_is_closed_enough(self):
        mesh = sphere(0.5, 0.5, 0.5, (100, 200, 100), segments=8, rings=5)
        self.assertGreater(len(mesh.faces), 20)
        self.assertAlmostEqual(mesh.bounds()[2], 1.0, places=2)

    def test_registry_has_all_player_classes_and_bosses(self):
        for sprite in ("player_harcos", "player_koborlo", "player_varazslo",
                       "player_zsivany", "goo", "yog", "fist_burning",
                       "fist_soiled", "fist_rotting", "fist_rusted",
                       "fist_bright", "fist_dark", "ghoul_dwarf", "pylon", "dm300"):
            mesh = build_model(sprite, (180, 120, 120))
            self.assertGreater(len(mesh.vertices), 0, sprite)
            self.assertGreater(len(mesh.faces), 0, sprite)

    def test_entity_scale_grows_for_bosses(self):
        class Fake:
            sprite = "goo"
            color = (90, 150, 70)
            radius = 24
            scale = 1.8

        _mesh, scale = model_for_entity(Fake())
        self.assertGreater(scale, 1.5)


class TestHeroRig(unittest.TestCase):
    def test_model_face_points_along_the_movement_direction(self):
        # The rig's face sits at local -Y; after hero_yaw() it must land on
        # the exact direction the hero walks and aims at (no backward walk).
        for facing in ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0),
                       (0.6, -0.8)):
            yaw = hero_yaw(facing)
            ca, sa = math.cos(yaw), math.sin(yaw)
            self.assertAlmostEqual(sa, facing[0], places=6)
            self.assertAlmostEqual(-ca, facing[1], places=6)

    def test_legs_stand_still_while_idle(self):
        angles, bob = hero_pose(False, 3.7)
        self.assertEqual(angles["leg_l"], 0.0)
        self.assertEqual(angles["leg_r"], 0.0)
        self.assertEqual(bob, 0.0)

    def test_legs_swing_while_walking(self):
        angles, bob = hero_pose(True, 3.7)
        self.assertNotEqual(angles["leg_l"], 0.0)
        self.assertNotEqual(angles["leg_r"], 0.0)
        self.assertGreater(bob, 0.0)

    def test_sprint_uses_a_faster_wider_cycle(self):
        walk_angles, walk_bob = hero_pose(True, 0.31)
        run_angles, run_bob = hero_pose(True, 0.31, sprint=True)
        self.assertNotAlmostEqual(walk_angles["leg_l"], run_angles["leg_l"], places=3)
        self.assertGreaterEqual(run_bob, walk_bob)

    def test_idle_attack_keeps_legs_still(self):
        angles, _bob = hero_pose(False, 1.2, 0.5)
        self.assertEqual(angles["leg_l"], 0.0)
        self.assertEqual(angles["leg_r"], 0.0)

    def test_every_weapon_has_an_attack_family(self):
        from game.data.items import WEAPONS
        families = {"blade", "axe", "blunt", "polearm", "whip", "ranged",
                    "thrown"}
        for key in WEAPONS:
            with self.subTest(weapon=key):
                self.assertIn(weapon_category(key), families)

    def test_each_family_swings_differently(self):
        # The same mid-swing instant must not look identical across families.
        poses = {family: play_weapon_attack_anim(family, 0.62)
                 for family in ("blade", "axe", "blunt", "polearm", "whip",
                                "ranged", "thrown")}
        signatures = {(round(p["arm"], 3), round(p["forward"], 3),
                       round(p["roll"], 3)) for p in poses.values()}
        self.assertEqual(len(signatures), len(poses))
        # A thrust pushes the weapon forward; an axe raises it overhead first.
        self.assertGreater(poses["polearm"]["forward"], 0.0)
        self.assertLess(play_weapon_attack_anim("axe", 0.2)["arm"], -0.5)


class TestCamera(unittest.TestCase):
    def test_target_projects_to_center_and_picking_roundtrips(self):
        camera = Camera3D()
        camera.snap_to(10.0, 8.0)
        projected = camera.project((10.0, 8.0, 0.0))
        self.assertIsNotNone(projected)
        sx, sy, depth = projected
        self.assertAlmostEqual(sx, camera.center_x, delta=1.0)
        self.assertAlmostEqual(sy, camera.center_y, delta=1.0)
        self.assertGreater(depth, 1.0)

        wx, wy = camera.screen_to_world(sx, sy)
        self.assertAlmostEqual(wx / TILE, 10.0, delta=0.05)
        self.assertAlmostEqual(wy / TILE, 8.0, delta=0.05)

    def test_points_behind_camera_are_rejected(self):
        camera = Camera3D()
        camera.snap_to(5.0, 5.0)
        self.assertIsNone(camera.project((5.0, 40.0, 0.0)))


class TestWorldRenderer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=77)
        cls.game.start_new_game("harcos", seed=77)

    def test_static_dungeon_geometry_is_built(self):
        game = self.game
        game.level.update_fov(game.player.x, game.player.y, force=True)
        game.draw()
        self.assertGreater(len(game.renderer._static), 500)
        self.assertTrue(any(face.kind == "floor" for face in game.renderer._static))

    def test_crossed_foliage_silhouettes_are_never_back_face_culled(self):
        game = self.game
        game.load_floor(11)
        game.draw()
        mushrooms = [face for face in game.renderer._static
                     if face.kind == "mushroom"]
        # The crossed silhouettes are the only seven-vertex mushroom faces.
        silhouettes = [face for face in mushrooms if len(face.verts) == 7]
        self.assertTrue(silhouettes)
        for face in silhouettes:
            self.assertTrue(face.two_sided)
            # Without the flag the back-face test would drop this face whenever
            # the camera sits on the far side of its normal, which is exactly
            # what turning the camera around a clump used to do.
            nx, ny, nz = face.normal
            cx, cy, cz = face.center
            camera = (cx - nx, cy - ny, cz - nz)
            dot = (nx * (camera[0] - cx) + ny * (camera[1] - cy) +
                   nz * (camera[2] - cz))
            self.assertLessEqual(dot, 0.0)
        # Closed foliage meshes still take part in the culling.
        self.assertTrue(any(not face.two_sided for face in mushrooms))
        game.load_floor(1)

    def test_boss_floors_render_without_errors(self):
        game = self.game
        for floor in (5, 15, 20, 26):
            game.load_floor(floor)
            game.draw()
            if floor == 15:
                self.assertIsNone(game.level.boss, "floor 15 boss is deferred")
            else:
                self.assertIsNotNone(game.level.boss)
            self.assertGreater(len(game.renderer._static), 200)
        # back to the first floor for the other tests
        game.load_floor(1)


class TestStairsCache(unittest.TestCase):
    def test_boss_death_reveals_stairs_without_a_cache_reset(self):
        game = Game(seed=77)
        game.start_new_game("harcos", seed=77)
        game.load_floor(20)
        renderer = game.renderer

        def stairs_faces():
            return [face for face in renderer._static
                    if face.kind.startswith("stairs")]

        game.draw()
        self.assertEqual(stairs_faces(), [],
                         "a living boss must hide the descent")
        boss = game.level.boss
        boss.alive = False
        game.engine._on_death(boss, None)
        # No reset_level() call: the same level with a new boss state has to
        # rebuild the cached static geometry on its own.
        game.draw()
        self.assertTrue(stairs_faces(),
                        "the stairs must appear once the boss is dead")


if __name__ == "__main__":
    unittest.main()
