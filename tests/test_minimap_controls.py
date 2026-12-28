"""Tests for the resizable, zoomable, pannable and persistent minimap."""

import os
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE, VIEW_W, VIEW_H  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.game import Game  # noqa: E402
from game.ui import minimap as mm  # noqa: E402
from game.ui.minimap import Minimap  # noqa: E402


def make_minimap(floor: int = 7, seed: int = 5, size=(640, 420)):
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface(size)
    level = DungeonGenerator(seed=seed).generate(floor)
    player = Player(level.start[0], level.start[1], "harcos")
    return Minimap(), surface, level, player


class TestMinimapSettings(unittest.TestCase):
    def test_defaults_are_larger_than_old_224x156(self):
        minimap = Minimap()
        self.assertGreaterEqual(minimap.width, 300)
        self.assertGreaterEqual(minimap.height, 200)
        self.assertEqual((minimap.zoom, minimap.follow), (1.0, True))
        self.assertGreater(mm.MAX_ZOOM, mm.MIN_ZOOM)
        self.assertEqual(mm.MIN_ZOOM, 1.0)
        self.assertGreater(mm.MAX_WIDTH, mm.DEFAULT_WIDTH)
        self.assertGreater(mm.MAX_HEIGHT, mm.DEFAULT_HEIGHT)

    def test_settings_roundtrip_and_validation(self):
        minimap = Minimap()
        minimap.apply_settings({"width": 430, "height": 280, "zoom": 2.0,
                                "pan_x": 12.5, "pan_y": 8.25, "follow": False})
        data = minimap.settings()
        self.assertEqual(data, {"width": 430, "height": 280, "zoom": 2.0,
                                "pan_x": 12.5, "pan_y": 8.25, "follow": False})
        reloaded = Minimap()
        reloaded.apply_settings(data, VIEW_W, VIEW_H)
        self.assertEqual(reloaded.settings(), data)

    def test_apply_settings_clamps_bad_values(self):
        minimap = Minimap()
        minimap.apply_settings({"width": 99999, "height": -50, "zoom": 99,
                                "pan_x": "nope", "pan_y": 1e300, "follow": 0},
                               VIEW_W, VIEW_H)
        self.assertLessEqual(minimap.height, mm.MAX_HEIGHT)
        self.assertGreaterEqual(minimap.width, mm.MIN_WIDTH)
        self.assertLessEqual(minimap.width, mm.MAX_WIDTH)
        self.assertEqual(minimap.zoom, mm.MAX_ZOOM)
        self.assertFalse(minimap.follow)
        self.assertTrue(all(abs(v) < 1e6 for v in minimap.pan))
        # Tiny viewport still keeps the panel inside and above min size.
        minimap.clamp_to_viewport(640, 360)
        self.assertGreaterEqual(minimap.width, mm.MIN_WIDTH)
        self.assertLessEqual(minimap.width, 640 - 32)
        self.assertGreaterEqual(minimap.height, mm.MIN_HEIGHT)
        self.assertLessEqual(minimap.height, 360 - 28)
        self.assertEqual(minimap.settings()["height"], minimap.height)

    def test_garbage_settings_fall_back_to_defaults(self):
        minimap = Minimap()
        minimap.apply_settings(None, VIEW_W, VIEW_H)
        self.assertEqual((minimap.width, minimap.height), (mm.DEFAULT_WIDTH, mm.DEFAULT_HEIGHT))
        self.assertEqual(minimap.zoom, 1.0)
        self.assertTrue(minimap.follow)
        minimap.apply_settings({"width": "x", "height": None, "zoom": "y"},
                               VIEW_W, VIEW_H)
        self.assertEqual((minimap.width, minimap.height), (mm.DEFAULT_WIDTH, mm.DEFAULT_HEIGHT))
        self.assertEqual(minimap.zoom, 1.0)


class TestMinimapControls(unittest.TestCase):
    def test_zoom_limits_and_reset(self):
        minimap, surface, level, player = make_minimap()
        minimap.draw(surface, level, player, (620, 10))
        fit_cell = minimap.cell
        for _ in range(20):
            minimap.zoom_by(1, player=player)
        self.assertEqual(minimap.zoom, mm.MAX_ZOOM)
        self.assertGreater(minimap.cell, fit_cell * 3)
        for _ in range(20):
            minimap.zoom_by(-1, player=player)
        self.assertEqual(minimap.zoom, mm.MIN_ZOOM)
        minimap.zoom_by(3, player=player)
        self.assertGreater(minimap.zoom, 1.0)
        minimap.reset_zoom(player)
        self.assertEqual(minimap.zoom, 1.0)

    def test_wheel_over_map_zooms_only_over_panel(self):
        minimap, surface, level, player = make_minimap()
        minimap.draw(surface, level, player, (620, 10))
        center = minimap.rect.center
        self.assertFalse(minimap.handle_wheel((4, 4), 1, player=player))
        self.assertEqual(minimap.zoom, 1.0)
        self.assertTrue(minimap.handle_wheel(center, 1, player=player))
        self.assertGreater(minimap.zoom, 1.0)
        self.assertTrue(minimap.handle_wheel(center, -1, player=player))
        self.assertAlmostEqual(minimap.zoom, 1.0)

    def test_pan_drag_disables_follow_and_toggle_recenters(self):
        minimap, surface, level, player = make_minimap()
        # Away from the border, where the map would stop panning.
        player.x, player.y = level.w * TILE / 2, level.h * TILE / 2
        minimap.draw(surface, level, player, (620, 10))
        minimap.zoom_by(2, player=player)
        minimap.draw(surface, level, player, (620, 10))
        pan_before = minimap.pan
        center = minimap.view_rect.center
        self.assertEqual(minimap.begin_pointer(center, 1), ("pan", None))
        self.assertTrue(minimap.pointer_motion((center[0] + 40, center[1] + 20)))
        result = minimap.end_pointer((center[0] + 40, center[1] + 20), 1)
        self.assertTrue(result["consumed"])
        self.assertTrue(result["changed"])
        self.assertFalse(result["click"])
        self.assertFalse(minimap.follow)
        self.assertNotEqual(minimap.pan, pan_before)
        # Short click on the map is a click (click-to-travel), not a drag.
        minimap.begin_pointer(center, 1)
        result = minimap.end_pointer(center, 1)
        self.assertTrue(result["click"])
        self.assertFalse(result["changed"])
        # Follow-lock snaps back to the hero's tile.
        self.assertTrue(minimap.toggle_follow(player))
        self.assertTrue(minimap.follow)
        self.assertAlmostEqual(minimap.pan[0], player.x / TILE, places=3)
        self.assertAlmostEqual(minimap.pan[1], player.y / TILE, places=3)
        self.assertFalse(minimap.toggle_follow(player))
        self.assertFalse(minimap.follow)

    def test_pan_keeps_view_inside_map(self):
        minimap, surface, level, player = make_minimap()
        minimap.draw(surface, level, player, (620, 10))
        minimap.zoom_by(3, player=player)
        minimap.draw(surface, level, player, (620, 10))
        center = minimap.view_rect.center
        minimap.begin_pointer(center, 2)
        minimap.pointer_motion((center[0] - 5000, center[1] - 5000))
        minimap.end_pointer((center[0] - 5000, center[1] - 5000), 2)
        minimap.draw(surface, level, player, (620, 10))
        view_w = minimap.view_rect.w / minimap.cell
        view_h = minimap.view_rect.h / minimap.cell
        if view_w < level.w:
            self.assertGreaterEqual(minimap.pan[0], view_w / 2 - 1e-6)
            self.assertLessEqual(minimap.pan[0], level.w - view_w / 2 + 1e-6)
        if view_h < level.h:
            self.assertGreaterEqual(minimap.pan[1], view_h / 2 - 1e-6)
            self.assertLessEqual(minimap.pan[1], level.h - view_h / 2 + 1e-6)

    def test_resize_grip_clamps_and_stays_on_screen(self):
        minimap, surface, level, player = make_minimap()
        minimap.clamp_to_viewport(640, 420)
        minimap.draw(surface, level, player, (620, 10))
        w0, h0 = minimap.width, minimap.height
        grip = (minimap.rect.x + 2, minimap.rect.bottom - 2)
        self.assertEqual(minimap.hit_resize(grip), "corner")
        self.assertEqual(minimap.begin_pointer(grip, 1), ("resize", "corner"))
        # Drag left and down: both dimensions grow, clamped to viewport/max.
        grow = (grip[0] - 600, grip[1] + 600)
        self.assertTrue(minimap.pointer_motion(grow))
        result = minimap.end_pointer(grow, 1)
        self.assertTrue(result["changed"])
        self.assertGreater(minimap.width, w0)
        self.assertGreater(minimap.height, h0)
        self.assertLessEqual(minimap.width, mm.MAX_WIDTH)
        self.assertLessEqual(minimap.height, mm.MAX_HEIGHT)
        minimap.draw(surface, level, player, (620, 10))
        self.assertGreaterEqual(minimap.rect.left, 0)
        self.assertGreaterEqual(minimap.rect.top, 0)
        # Drag right and up past the minimum: clamped to MIN_WIDTH/HEIGHT.
        grip = (minimap.rect.x + 2, minimap.rect.bottom - 2)
        minimap.begin_pointer(grip, 1)
        shrink = (grip[0] + 2000, grip[1] - 2000)
        minimap.pointer_motion(shrink)
        minimap.end_pointer(shrink, 1)
        self.assertEqual((minimap.width, minimap.height),
                         (mm.MIN_WIDTH, mm.MIN_HEIGHT))

    def test_buttons_zoom_reset_follow_and_size(self):
        minimap, surface, level, player = make_minimap()
        minimap.draw(surface, level, player, (620, 10))
        self.assertEqual(set(minimap.buttons),
                         {"zoom_out", "zoom_in", "reset", "follow", "size"})
        for rect in minimap.buttons.values():
            self.assertTrue(minimap.rect.contains(rect))
        plus = minimap.buttons["zoom_in"].center
        self.assertEqual(minimap.begin_pointer(plus, 1), ("button", "zoom_in"))
        minimap.zoom_by(1, player=player)
        minimap.draw(surface, level, player, (620, 10))
        reset = minimap.buttons["reset"].center
        self.assertEqual(minimap.hit_button(reset), "reset")
        minimap.reset_zoom(player)
        self.assertEqual(minimap.zoom, 1.0)
        minimap.draw(surface, level, player, (620, 10))
        follow = minimap.buttons["follow"].center
        self.assertEqual(minimap.hit_button(follow), "follow")
        minimap.toggle_follow(player)
        self.assertFalse(minimap.follow)
        minimap.draw(surface, level, player, (620, 10))
        size = minimap.buttons["size"].center
        self.assertEqual(minimap.hit_button(size), "size")
        before = (minimap.width, minimap.height)
        after = minimap.cycle_size(VIEW_W, VIEW_H)
        self.assertNotEqual(before, after)
        self.assertLessEqual(minimap.width, mm.MAX_WIDTH)
        self.assertLessEqual(minimap.height, mm.MAX_HEIGHT)

    def test_tile_at_matches_view_geometry(self):
        minimap, surface, level, player = make_minimap()
        minimap.draw(surface, level, player, (620, 10))
        pos = (minimap.origin[0] + 2.5 * minimap.cell,
               minimap.origin[1] + 1.5 * minimap.cell)
        self.assertEqual(minimap.tile_at(pos), (2, 1))
        self.assertIsNone(minimap.tile_at((2, 2)))  # outside the panel
        minimap.zoom_by(2, player=player)
        minimap.draw(surface, level, player, (620, 10))
        hero_pos = (minimap.origin[0] + (player.x / TILE) * minimap.cell,
                    minimap.origin[1] + (player.y / TILE) * minimap.cell)
        self.assertEqual(minimap.tile_at(hero_pos),
                         (int(player.x // TILE), int(player.y // TILE)))

    def test_cycle_size_respects_small_viewport(self):
        minimap = Minimap()
        minimap.clamp_to_viewport(560, 380)
        for _ in range(6):
            w, h = minimap.cycle_size(560, 380)
            self.assertGreaterEqual(w, mm.MIN_WIDTH)
            self.assertGreaterEqual(h, mm.MIN_HEIGHT)
            self.assertLessEqual(w, 560 - 32)
            self.assertLessEqual(h, 380 - 28)


class TestMinimapGameIntegration(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self._old_dir = os.environ.get("DOTEYE_SETTINGS_DIR")
        os.environ["DOTEYE_SETTINGS_DIR"] = self._temp.name
        self.game = Game(seed=31)
        self.game.start_new_game("harcos", seed=31)
        self.game.audio.muted = True

    def tearDown(self):
        if self._old_dir is None:
            os.environ.pop("DOTEYE_SETTINGS_DIR", None)
        else:
            os.environ["DOTEYE_SETTINGS_DIR"] = self._old_dir
        self._temp.cleanup()

    def test_actions_persist_and_reload_after_restart(self):
        game = self.game
        game.draw()
        game._minimap_action("zoom_in")
        game._minimap_action("zoom_in")
        game._minimap_action("size")
        game._minimap_action("follow")  # turns follow-lock off
        self.assertFalse(game.minimap.follow)
        saved = game.minimap.settings()
        self.assertGreater(saved["zoom"], 1.0)

        settings = __import__("game.paths", fromlist=["load_settings"]).load_settings()
        self.assertEqual(settings["minimap"], saved)

        reloaded = Game(seed=31)
        self.assertEqual(reloaded.minimap.settings()["width"], saved["width"])
        self.assertEqual(reloaded.minimap.settings()["height"], saved["height"])
        self.assertAlmostEqual(reloaded.minimap.zoom, saved["zoom"], places=3)
        self.assertFalse(reloaded.minimap.follow)

    def test_follow_key_recenters_and_resolution_change_clamps(self):
        game = self.game
        game.draw()
        for _ in range(3):
            game._minimap_action("zoom_in")
        game.draw()
        game._minimap_action("follow")
        self.assertFalse(game.minimap.follow)
        game.minimap.pan = (0.0, 0.0)
        game._minimap_action("follow")
        game.draw()
        self.assertTrue(game.minimap.follow)
        view_w = game.minimap.view_rect.w / game.minimap.cell
        view_h = game.minimap.view_rect.h / game.minimap.cell
        hero_x = game.player.x / TILE
        hero_y = game.player.y / TILE
        expected_x = (game.level.w / 2.0 if view_w >= game.level.w else
                      min(max(hero_x, view_w / 2.0), game.level.w - view_w / 2.0))
        expected_y = (game.level.h / 2.0 if view_h >= game.level.h else
                      min(max(hero_y, view_h / 2.0), game.level.h - view_h / 2.0))
        self.assertAlmostEqual(game.minimap.pan[0], expected_x, places=3)
        self.assertAlmostEqual(game.minimap.pan[1], expected_y, places=3)
        if abs(hero_x - expected_x) < 1e-6:
            self.assertAlmostEqual(game.minimap.pan[0], hero_x, places=3)
        # Oversized saved panel is clamped on a smaller viewport.
        game.minimap.width = 900
        game.minimap.height = 700
        game.minimap.clamp_to_viewport(640, 360)
        self.assertLessEqual(game.minimap.width, 640 - 32)
        self.assertLessEqual(game.minimap.height, 360 - 28)
        game.draw()

    def test_minimap_controls_work_in_new_floor_viewer(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.start_floor_viewer(depth=12)
        game.audio.muted = True
        self.assertTrue(game.viewer_active)
        game.draw()
        minimap = game.minimap
        center = minimap.view_rect.center
        self.assertTrue(minimap.handle_wheel(center, 1, player=game.player))
        self.assertGreater(minimap.zoom, 1.0)
        game._minimap_action("size")
        game.draw()
        grip = (minimap.rect.x + 2, minimap.rect.bottom - 2)
        minimap.begin_pointer(grip, 1)
        minimap.pointer_motion((grip[0] - 60, grip[1] + 40))
        minimap.end_pointer((grip[0] - 60, grip[1] + 40), 1)
        game._minimap_action("reset")
        game._minimap_action("zoom_in")
        game._minimap_action("follow")
        game.draw()
        # Viewer promises stay intact: always invulnerable, infinite stamina.
        self.assertTrue(game.player.viewer_invulnerable)
        game.player.stamina = 0.0
        game.update(1 / 30)
        self.assertEqual(game.player.stamina, float(game.player.max_stamina))
        self.assertTrue(game.player.viewer_invulnerable)
        hp = game.player.hp
        game.player.take_damage(999)
        self.assertEqual(game.player.hp, hp)
        self.assertEqual(game.floor, 12)


if __name__ == "__main__":
    unittest.main()
