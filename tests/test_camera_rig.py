"""Tests for the CameraRig state machine and its adaptive profiles."""

import math
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import FLOOR, WALL, Room
from game.game import Game
from game.render3d.camera import DEFAULT_TILT, FOLLOW_DISTANCE
from game.render3d.camera import (
    Camera3D,
    CameraRig,
    DEFAULT_DISTANCE,
    DEFAULT_PITCH,
    DEFAULT_YAW,
    LOOKAHEAD_MAX,
    MAX_DISTANCE,
    MIN_DISTANCE,
    PROFILE_OFFSETS,
)


def _fake_level(rooms, corridor=False, size=30, floor_rect=None):
    tiles = [[WALL] * size for _ in range(size)]
    if floor_rect is not None:
        x0, y0, x1, y1 = floor_rect
        for y in range(y0, y1):
            for x in range(x0, x1):
                tiles[y][x] = FLOOR
    if corridor:
        for x in range(4, size - 4):
            tiles[15][x] = FLOOR
    level = SimpleNamespace(rooms=list(rooms), arena_room=None, tiles=tiles,
                            w=size, h=size)
    return level


class TestRotationAndDamping(unittest.TestCase):
    def test_right_rotation_is_clockwise_and_left_is_counterclockwise(self):
        camera = CameraRig()
        camera.set_yaw(0.0, immediate=True)
        self.assertAlmostEqual(camera.forward[0], 0.0, places=5)
        self.assertAlmostEqual(camera.forward[1], -1.0, places=5)
        camera.rotate(math.radians(90.0))          # positive: turn right
        for _ in range(240):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.forward[0], 1.0, places=3)
        self.assertAlmostEqual(camera.forward[1], 0.0, places=3)
        self.assertAlmostEqual(camera.right[0], 0.0, places=3)
        self.assertAlmostEqual(camera.right[1], 1.0, places=3)
        camera.rotate(math.radians(-90.0))         # left: back to the start
        for _ in range(240):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.forward[0], 0.0, places=3)
        self.assertAlmostEqual(camera.forward[1], -1.0, places=3)
        self.assertIs(Camera3D, CameraRig)

    def test_rotation_is_damped_and_dt_is_clamped(self):
        camera = CameraRig()
        camera.set_yaw(0.0, immediate=True)
        camera.rotate(math.radians(60.0))
        self.assertEqual(camera.yaw, 0.0)          # goal changed, render not yet
        self.assertAlmostEqual(math.degrees(camera.desired_yaw), -60.0, places=5)
        camera.update(10.0)                        # long frame -> clamped to 0.05 s
        moved = abs(camera.yaw)
        self.assertGreater(moved, 0.0)
        self.assertLess(moved, math.radians(60.0))
        expected = math.radians(60.0) * (1.0 - math.exp(-18.0 * 0.05))
        self.assertAlmostEqual(moved, expected, places=5)

    def test_pitch_is_clamped_and_manual_pitch_is_immediate(self):
        camera = CameraRig()
        camera.set_pitch(5)
        self.assertEqual(camera.base_pitch_deg, 20.0)
        self.assertEqual(camera.pitch_deg, 20.0)
        camera.set_pitch(90)
        self.assertEqual(camera.pitch_deg, 70.0)
        camera.adjust_pitch(-10)
        self.assertEqual(camera.base_pitch_deg, 60.0)

    def test_render_vectors_are_preallocated_and_reused(self):
        camera = CameraRig()
        position = camera.position
        look = camera._look
        forward = camera.forward
        camera.snap_to(3.0, 4.0)
        camera.rotate(0.4)
        for _ in range(30):
            camera.update(1 / 60)
            camera.position
        self.assertIs(camera.position, position)
        self.assertIs(camera._look, look)
        self.assertIs(camera.forward, forward)


class TestAdaptiveProfiles(unittest.TestCase):
    def test_context_detects_corridor_small_room_and_open_hall(self):
        camera = CameraRig()
        corridor = _fake_level([], corridor=True)
        camera.update_context(corridor, 10.0, 15.0)
        self.assertEqual(camera.context_kind, 0)
        small = _fake_level([Room(2, 2, 5, 5)], floor_rect=(2, 2, 7, 7))
        camera.update_context(small, 4.0, 4.0)
        self.assertEqual(camera.context_kind, 1)
        hall = _fake_level([Room(2, 2, 12, 12)], floor_rect=(2, 2, 14, 14))
        camera.update_context(hall, 8.0, 8.0)
        self.assertEqual(camera.context_kind, 2)
        arena = _fake_level([Room(1, 1, 8, 8)], floor_rect=(1, 1, 9, 9))
        arena.arena_room = arena.rooms[0]
        camera.update_context(arena, 4.0, 4.0)
        self.assertEqual(camera.context_kind, 2)

    def test_auto_profile_glides_and_manual_zoom_pitch_stick(self):
        camera = CameraRig()
        camera.snap_to(8.0, 8.0)
        camera.set_pitch(40.0)
        camera.zoom_to(8.0, immediate=True)
        hall = _fake_level([Room(2, 2, 12, 12)], floor_rect=(2, 2, 14, 14))
        camera.update_context(hall, 8.0, 8.0)
        camera.update(1 / 60)
        # Smooth: the first frame only moves a fraction of the profile offset.
        self.assertGreater(camera.profile_distance_offset, 0.0)
        self.assertLess(camera.profile_distance_offset,
                        PROFILE_OFFSETS[2][0])
        for _ in range(300):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.profile_distance_offset,
                               PROFILE_OFFSETS[2][0], places=2)
        self.assertAlmostEqual(camera.distance,
                               min(MAX_DISTANCE, 8.0 + PROFILE_OFFSETS[2][0]),
                               places=2)
        self.assertAlmostEqual(camera.pitch_deg,
                               40.0 + PROFILE_OFFSETS[2][1], places=1)
        # Manual values were never overwritten by the profile.
        self.assertAlmostEqual(camera.base_distance, 8.0, places=3)
        self.assertAlmostEqual(camera.base_pitch_deg, 40.0, places=3)
        corridor = _fake_level([], corridor=True)
        camera.update_context(corridor, 10.0, 15.0)
        for _ in range(300):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.profile_distance_offset,
                               PROFILE_OFFSETS[0][0], places=2)
        self.assertAlmostEqual(camera.distance,
                               max(MIN_DISTANCE, 8.0 + PROFILE_OFFSETS[0][0]),
                               places=2)
        self.assertAlmostEqual(camera.pitch_deg,
                               40.0 + PROFILE_OFFSETS[0][1], places=1)
        self.assertAlmostEqual(camera.base_distance, 8.0, places=3)

    def test_wheel_and_pitch_are_immediate_and_not_reverted(self):
        camera = CameraRig()
        hall = _fake_level([Room(2, 2, 12, 12)], floor_rect=(2, 2, 14, 14))
        camera.update_context(hall, 8.0, 8.0)
        camera.zoom(-2.0)
        self.assertAlmostEqual(camera.base_distance, 7.5, places=3)
        camera.adjust_pitch(5.0)
        self.assertEqual(camera.pitch_deg, 40.0)
        for _ in range(600):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.base_distance, 7.5, places=3)
        self.assertAlmostEqual(camera.base_pitch_deg, 40.0, places=3)
        self.assertAlmostEqual(camera.distance,
                               min(MAX_DISTANCE, 7.5 + PROFILE_OFFSETS[2][0]),
                               places=2)
        self.assertAlmostEqual(camera.pitch_deg,
                               40.0 + PROFILE_OFFSETS[2][1], places=1)


class TestFollowMode(unittest.TestCase):
    def test_smooth_follow_and_lookahead(self):
        camera = CameraRig()
        camera.snap_to(10.0, 10.0)
        camera.set_lookahead(50.0, 0.0)            # clamped to LOOKAHEAD_MAX
        self.assertAlmostEqual(camera.lookahead_goal[0], LOOKAHEAD_MAX,
                               places=4)
        camera.follow(10.0, 10.0, None, smooth=True)
        camera.update(1 / 60)
        self.assertGreater(camera.lookahead[0], 0.0)
        self.assertLess(camera.lookahead[0], LOOKAHEAD_MAX)
        self.assertGreater(camera.target[0], 10.0)
        for _ in range(300):
            camera.update(1 / 60)
        self.assertAlmostEqual(camera.lookahead[0], LOOKAHEAD_MAX, places=2)
        self.assertAlmostEqual(camera.target[0], 10.0 + LOOKAHEAD_MAX,
                               places=2)

    def test_deadzone_ignores_microscopic_hero_steps(self):
        camera = CameraRig()
        camera.snap_to(10.0, 10.0)
        camera.follow(10.002, 10.0, None, smooth=True)
        for _ in range(30):
            camera.update(1 / 60)
        self.assertEqual(camera.target, [10.0, 10.0])
        camera.follow(10.5, 10.0, None, smooth=True)
        camera.update(1 / 60)
        self.assertGreater(camera.target[0], 10.0)
        self.assertLess(camera.target[0], 10.5)

    def test_teleport_jump_snaps_the_target(self):
        camera = CameraRig()
        camera.snap_to(5.0, 5.0)
        camera.update(1 / 60)
        camera.follow(20.0, 5.0, None, smooth=True)
        self.assertEqual(camera.target, [20.0, 5.0])
        self.assertEqual(camera.lookahead, [0.0, 0.0])

    def test_dt_clamp_keeps_follow_smooth(self):
        camera = CameraRig()
        camera.snap_to(5.0, 5.0)
        camera.follow(7.0, 5.0, None, smooth=True)
        camera.update(1 / 60)
        first = camera.target[0]
        self.assertGreater(first, 5.0)
        self.assertLess(first, 7.0)
        camera2 = CameraRig()
        camera2.snap_to(5.0, 5.0)
        camera2.follow(7.0, 5.0, None, smooth=True)
        camera2.update(5.0)                         # clamped to 0.05 s
        self.assertLess(camera2.target[0], 5.0 + 2.0 * 0.5)


class TestFreeModeAndCursor(unittest.TestCase):
    def test_toggle_keeps_orientation_zoom_and_position(self):
        camera = CameraRig()
        camera.snap_to(6.0, 7.0)
        camera.set_yaw(0.7, immediate=True)
        camera.set_pitch(55.0)
        camera.zoom_to(6.5, immediate=True)
        target = list(camera.target)
        self.assertEqual(camera.toggle_mode(), "free")
        self.assertAlmostEqual(camera.yaw, 0.7, places=6)
        self.assertAlmostEqual(camera.pitch_deg, 55.0, places=6)
        self.assertAlmostEqual(camera.distance, 6.5, places=6)
        self.assertEqual(camera.target, target)
        camera.pan(2.0, -1.5)
        self.assertAlmostEqual(camera.target[0], target[0] + 2.0, places=3)
        self.assertAlmostEqual(camera.target[1], target[1] - 1.5, places=3)
        level = _fake_level([], size=30)
        camera.pan(999.0, 999.0)
        camera.clamp_free(level)
        self.assertEqual(camera.target, [29.5, 29.5])
        self.assertEqual(camera.toggle_mode(), "follow")
        self.assertAlmostEqual(camera.yaw, 0.7, places=6)
        self.assertAlmostEqual(camera.distance, 6.5, places=6)

    def test_edge_pan_arrow_follows_real_movement_and_overlay_clears_it(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.camera_mode = "free"
        game.hover_target = None
        points = [(2.0, 100.0), (game.view_w - 2.0, 100.0),
                  (300.0, 2.0), (300.0, game.view_h - 2.0)]
        expected = [("pan", -1, 0), ("pan", 1, 0),
                    ("pan", 0, -1), ("pan", 0, 1)]
        for point, want in zip(points, expected):
            game._mouse_canvas = lambda p=point: p
            self.assertEqual(game._cursor_state(), want)
        # Free-mode edge pan itself moves the camera in that same direction.
        game._mouse_canvas = lambda: (game.view_w - 2.0, 100.0)
        camera = game.renderer.camera
        before, right = list(camera.target), tuple(camera.right)
        from unittest.mock import patch
        with patch("pygame.mouse.get_focused", return_value=True):
            game._update_edge_pan(0.2)
        self.assertGreater(sum((a - b) * r for a, b, r in zip(camera.target, before, right)), 0.1)
        # Opening an overlay pauses orbit and clears the drag state.
        game.show_inventory = True
        game._drag = {"button": 3, "pos": (0, 0), "origin": (0, 0),
                      "distance": 0.0, "pan": False}
        yaw = game.renderer.camera.desired_yaw
        game._on_key(pygame.K_e)
        held = {pygame.K_e}
        with patch("pygame.key.get_pressed", return_value=type("Keys", (), {"__getitem__": lambda _s, k: k in held})()):
            game.update(1 / 60)
        self.assertEqual(game.renderer.camera.desired_yaw, yaw)
        self.assertIsNone(game._drag)
        self.assertEqual(game._cursor_state(), "arrow")
        game.show_inventory = False
        # After closing, the next frame serves the real state again.
        game.update(1 / 60)
        self.assertEqual(game._cursor_state(), ("pan", 1, 0))

    def test_free_mode_returns_smoothly_on_focus_and_key(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        # Keep enemies from interrupting the deterministic camera checks.
        game.level.entities = [game.player]
        camera = game.renderer.camera
        game._on_key(pygame.K_v)
        self.assertEqual(camera.mode, "first")
        game._on_key(pygame.K_v)
        self.assertEqual(camera.mode, "free")
        camera.pan(3.0, 0.0)
        moved = tuple(camera.target)
        game._on_key(pygame.K_v)
        self.assertEqual(camera.mode, "follow")
        self.assertEqual(tuple(camera.target), moved)   # no jump on switch
        for _ in range(180):
            game.update(1 / 60)
        self.assertAlmostEqual(camera.target[0], game.player.x / TILE, places=2)
        self.assertAlmostEqual(camera.target[1], game.player.y / TILE, places=2)
        # Home: smooth return to the hero and the base profile.
        camera.zoom_to(4.0, immediate=True)
        camera.set_pitch(60.0)
        camera.set_yaw(1.0, immediate=True)
        game._on_key(pygame.K_HOME)
        self.assertEqual(camera.mode, "follow")
        self.assertAlmostEqual(camera.base_distance, FOLLOW_DISTANCE, places=3)
        self.assertAlmostEqual(camera.tilt, DEFAULT_TILT, places=3)
        for _ in range(300):
            game.update(1 / 60)
        facing = game.player.facing
        self.assertAlmostEqual(camera.forward[0], facing[0], places=2)
        self.assertAlmostEqual(camera.forward[1], facing[1], places=2)

    def test_free_mode_auto_returns_when_hero_walks_far_away(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.level.entities = [game.player]
        game._free_from_masonry = lambda: None      # he is moved straight through walls here
        game.camera_mode = "free"
        camera = game.renderer.camera
        camera.pan(4.0, 0.0)
        free_target = tuple(camera.target)
        # A short move keeps the free camera exactly where it is.
        game.player.x += TILE
        game.update(1 / 60)
        self.assertEqual(camera.mode, "free")
        self.assertAlmostEqual(camera.target[0], free_target[0], places=2)
        # Walking beyond the return distance gives control back to follow.
        for _ in range(7):
            game.player.x += TILE
            game.update(1 / 60)
        self.assertEqual(camera.mode, "follow")
        for _ in range(120):
            game.update(1 / 60)
        self.assertLess(abs(camera.target[0] - game.player.x / TILE), 2.5)


class TestGameCameraIntegration(unittest.TestCase):
    def test_floor_load_snaps_without_cross_map_flight(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        camera = game.renderer.camera
        camera.pan(5.0, 5.0)
        camera.target_goal[0] += 20.0
        game.load_floor(2, intro=False)
        self.assertAlmostEqual(camera.target[0], game.player.x / TILE, places=2)
        self.assertAlmostEqual(camera.target[1], game.player.y / TILE, places=2)
        self.assertEqual(camera.offset, [0.0, 0.0])

    def test_teleport_in_follow_mode_snaps_the_camera(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.level.entities = [game.player]
        camera = game.renderer.camera
        before = tuple(camera.target)
        room = max(game.level.rooms, key=lambda r: abs(r.center[0] - game.player.x / TILE)
                   + abs(r.center[1] - game.player.y / TILE))
        game.player.x = (room.center[0] + 0.5) * TILE
        game.player.y = (room.center[1] + 0.5) * TILE
        game._sync_camera(1 / 60)
        self.assertNotEqual(tuple(camera.target), before)
        self.assertAlmostEqual(camera.target[0], game.player.x / TILE, places=2)
        self.assertAlmostEqual(camera.target[1], game.player.y / TILE, places=2)

    def test_lookahead_follows_movement_and_active_target(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game._mouse_canvas = lambda: (0.0, 0.0)     # corner: cursor ignored
        game.player.moving = True
        game.player.facing = (1.0, 0.0)
        lx, ly = game._camera_lookahead_goal(None)
        self.assertAlmostEqual(lx, game.CAMERA_LOOKAHEAD_MOVE, places=3)
        self.assertAlmostEqual(ly, 0.0, places=3)
        target = SimpleNamespace(x=game.player.x + 3 * TILE,
                                 y=game.player.y, alive=True)
        lx, ly = game._camera_lookahead_goal(target)
        self.assertGreater(lx, game.CAMERA_LOOKAHEAD_MOVE)
        self.assertLessEqual(math.hypot(lx, ly), LOOKAHEAD_MAX + 1e-6)

    def test_top_button_and_key_switch_camera_mode(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.draw()
        rect = next(r for r, action in game.hud.top_buttons
                    if action == "camera")
        game._on_click(rect.center, 1)
        self.assertEqual(game.camera_mode, "first")
        game._on_click(rect.center, 1)
        self.assertEqual(game.camera_mode, "free")
        game.draw()
        label_rect = next(r for r, action in game.hud.top_buttons
                          if action == "camera")
        self.assertEqual(label_rect, rect)
        game._on_click(rect.center, 1)
        self.assertEqual(game.camera_mode, "follow")

    def test_fov_updates_in_place_and_keeps_the_set_object(self):
        level = DungeonGenerator(seed=21).generate(1)
        old_visible = level.visible
        version = level.fov_version
        level.update_fov(level.start[0] + 2.0, level.start[1], radius=10)
        self.assertEqual(level.fov_version, version)   # below the 18 px threshold
        level.update_fov(level.start[0] + 4 * TILE, level.start[1],
                         radius=10, force=True)
        self.assertIs(level.visible, old_visible)
        self.assertGreater(level.fov_version, version)

    def test_snap_to_target_cuts_the_render_position_immediately(self):
        camera = CameraRig()
        camera.follow(1.0, 1.0, None, smooth=True)
        camera.snap_to_target(9.0, 7.0)
        self.assertEqual(tuple(camera.target), (9.0, 7.0))
        self.assertEqual(tuple(camera.target_goal), (9.0, 7.0))

    def test_mirror_copies_use_the_cached_low_poly_mesh(self):
        from game.render3d.models import model_for_entity
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.player.inventory["mirror_image"] = 1
        game.player.use_cooldown = 0.0
        game.engine.use_item("mirror_image")
        self.assertGreaterEqual(len(game.level.mirror_images), 2)
        mesh_a, _scale = model_for_entity(game.level.mirror_images[0])
        mesh_b, _scale = model_for_entity(game.level.mirror_images[1])
        self.assertIs(mesh_a, mesh_b)              # cached copy mesh
        self.assertLessEqual(len(mesh_a.faces), 60)
        game.draw()
        self.assertIsNotNone(game.renderer._alpha_surface)
        game.draw()
        self.assertIsNotNone(game.renderer._alpha_surface)


if __name__ == "__main__":
    unittest.main()
