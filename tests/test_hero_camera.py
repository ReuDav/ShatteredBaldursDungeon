"""The cameras of the running game: behind the hero, through his eyes, free."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core import gore
from game.core.world import FLOOR, WALL
from game.data.bestiary import make_monster
from game.game import Game
from game.render3d.camera import (CHEST, EYES, FOLLOW_DISTANCE, GAZE_MAX, KNEES, MIN_DISTANCE, TILT_MAX, TILT_MIN,
                                  CameraRig)


class TestCamera(unittest.TestCase):
    def setUp(self):
        self.game = game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=5)
        game.transition = game.popup = None
        level, hero = game.level, game.player
        level.entities[:] = [hero]
        # A room of our own: 16 x 12, far from everything else.
        for ty in range(4, 30):
            for tx in range(4, 34):
                level.tiles[ty][tx] = FLOOR if 8 <= tx < 24 and 8 <= ty < 20 else WALL
        for things in (level.chests, level.items, level.bone_piles, level.traps, level.vegetation, level.signs,
                       level.decor_props, level.torches):
            things.clear()
        level.solid_props.clear()
        level.vegetation_blocks.clear()
        level.opened_doors.clear()
        level.topology_version += 1
        self.stand(16, 14)
        self.camera = game.renderer.camera

    def stand(self, tx, ty, facing=(1.0, 0.0)):
        game, hero = self.game, self.game.player
        hero.x, hero.y, hero.facing = (tx + 0.5) * TILE, (ty + 0.5) * TILE, facing
        game.level.update_fov(hero.x, hero.y, force=True)
        game._camera_last_hero[:] = [hero.x, hero.y]
        game._snap_behind()

    def drag(self, dx, dy, frames=1):
        game = self.game
        game._drag = {"button": 3, "pos": (600, 300), "origin": (600, 300), "distance": 0.0, "pan": False}
        game._mouse_logical = lambda: (600 + dx, 300 + dy)
        game._on_motion()
        game._on_release((600 + dx, 300 + dy), 3)
        del game._mouse_logical
        for _ in range(frames):
            game.update(1 / 60)

    def test_it_stands_behind_his_back(self):
        camera, hero = self.camera, self.game.player
        self.assertEqual((camera.mode, camera.view), ("follow", "behind"))
        for facing in ((1.0, 0.0), (0.0, 1.0), (-0.6, 0.8)):
            self.stand(16, 14, facing)
            x, y, z = camera.position
            back = (hero.x / TILE - x, hero.y / TILE - y)
            length = math.hypot(*back)
            self.assertAlmostEqual(back[0] / length, facing[0], places=4)
            self.assertAlmostEqual(back[1] / length, facing[1], places=4)
            self.assertAlmostEqual(math.dist((x, y, z), (hero.x / TILE, hero.y / TILE, CHEST)), FOLLOW_DISTANCE, places=3)
            self.assertGreater(z, CHEST)

    def walk(self, key, frames):
        """Hold one movement key; returns how far the lens turned in between."""
        game, held = self.game, {key}

        class Keys:
            def __getitem__(self, code):
                return code in held

        real, pygame.key.get_pressed = pygame.key.get_pressed, lambda: Keys()
        game._window_focused = True
        game._mouse_logical = lambda: (500, 300)
        turned = 0.0
        try:
            yaw = self.camera.yaw
            for _ in range(frames):
                game.update(1 / 60)
                turned += abs(math.remainder(self.camera.yaw - yaw, math.tau))
                yaw = self.camera.yaw
        finally:
            pygame.key.get_pressed = real
            del game._mouse_logical
        return turned

    def test_steps_never_turn_it(self):
        camera, hero = self.camera, self.game.player
        for mode in ("follow", "first"):
            self.game._set_camera_mode(mode)
            for key, side, ahead in ((pygame.K_a, -1, 0), (pygame.K_d, 1, 0), (pygame.K_s, 0, -1), (pygame.K_w, 0, 1)):
                self.stand(16, 14)
                fx, fy = camera.forward[:2]
                rx, ry = camera.right[:2]
                x, y = hero.x, hero.y
                self.assertEqual(self.walk(key, 60), 0.0, (mode, key))
                dx, dy = hero.x - x, hero.y - y         # a straight line, not a circle
                self.assertGreater(math.hypot(dx, dy), TILE)
                length = math.hypot(dx, dy)
                self.assertAlmostEqual((dx * rx + dy * ry) / length, side, places=3)
                self.assertAlmostEqual((dx * fx + dy * fy) / length, ahead, places=3)

    def test_walking_by_click_does_not_turn_it_either(self):
        game, camera, hero = self.game, self.camera, self.game.player
        yaw = camera.desired_yaw
        for facing in ((0.0, 1.0), (0.0, -1.0), (-1.0, 0.0)):
            hero.facing, hero.moving = facing, True
            for _ in range(60):
                game._stay_with_hero(camera, 1 / 60)
            self.assertEqual(camera.desired_yaw, yaw)

    def test_q_and_e_turn_his_head(self):
        game, camera = self.game, self.camera
        calls = []
        game._interact_nearby = lambda: calls.append("open")
        game._bolt_nearby_door = lambda: calls.append("bolt")
        game._set_camera_mode("first")
        for key, side in ((pygame.K_q, -1), (pygame.K_e, 1), (pygame.K_COMMA, -1), (pygame.K_PERIOD, 1)):
            self.stand(16, 14)
            right = tuple(camera.right[:2])
            game._on_key(key)
            self.assertGreater(self.walk(key, 20), 0.3)
            self.assertGreater(side * (camera.forward[0] * right[0] + camera.forward[1] * right[1]), 0.3)
        self.assertEqual(calls, [])
        game._on_key(pygame.K_LCTRL)
        game._on_key_up(pygame.K_LCTRL)
        self.assertEqual(calls, ["open"])
        game._on_key(pygame.K_LCTRL)                    # Ctrl+Q bolts and does not open as well
        game._on_key(pygame.K_q)
        game._on_key_up(pygame.K_LCTRL)
        self.assertEqual(calls, ["open", "bolt"])
        game._on_key(pygame.K_LCTRL)                    # Ctrl+wheel scrolls the log only
        game._mouse_logical = lambda: (500, 300)
        game._wheel_zoom(1, pygame.KMOD_CTRL)
        del game._mouse_logical
        game._on_key_up(pygame.K_LCTRL)
        self.assertEqual(calls, ["open", "bolt"])
        game._set_camera_mode("follow")                 # elsewhere everything is as it was
        self.stand(16, 14)
        self.assertEqual(self.walk(pygame.K_q, 10), 0.0)
        for key in (pygame.K_e, pygame.K_q, pygame.K_LCTRL):
            game._on_key(key)
            game._on_key_up(key)
        self.assertEqual(calls, ["open", "bolt", "open", "bolt"])

    def test_ctrl_opens_a_real_door(self):
        from game.core.world import DOOR
        game, level = self.game, self.game.level
        level.tiles[14][17] = DOOR
        level.topology_version += 1
        self.stand(16, 14)
        game._set_camera_mode("first")
        states = []
        for _ in range(2):
            states.append((17, 14) in level.opened_doors)
            game._on_key(pygame.K_LCTRL)
            game._on_key_up(pygame.K_LCTRL)
        states.append((17, 14) in level.opened_doors)
        self.assertEqual(states, [False, True, False])

    def test_the_right_button_turns_and_tips_it(self):
        camera = self.camera
        yaw, tilt = camera.desired_yaw, camera.tilt
        self.drag(120, 0)
        self.assertAlmostEqual(camera.desired_yaw, yaw - 120 * 0.006, places=4)
        self.assertEqual(camera.tilt, tilt)
        self.drag(0, 100)
        self.assertAlmostEqual(camera.tilt, tilt + 22.0, places=3)
        high = camera.position[2]
        self.drag(0, -4000, frames=90)                  # from the floor, looking up at him
        self.assertEqual(camera.tilt, TILT_MIN)
        self.assertLess(camera.position[2], min(0.4, high))
        self.assertGreater(camera.position[2], 0.05)
        self.assertGreater(camera._look[2], 0.3)
        self.drag(0, 9000, frames=90)
        self.assertEqual(camera.tilt, TILT_MAX)
        self.assertLess(camera._look[2], -0.95)
        # A short press without a drag is still a click.
        clicks = []
        self.game._on_click = lambda pos, button=1: clicks.append(button)
        self.drag(2, 1)
        self.assertEqual(clicks, [3])

    def test_walls_never_hide_him(self):
        game, camera, hero = self.game, self.camera, self.game.player
        for spot, facing in (((8, 14), (1.0, 0.0)), ((9, 14), (1.0, 0.0)), ((10, 9), (0.0, 1.0)), ((23, 19), (-0.7, -0.7)),
                             ((11, 14), (1.0, 0.0))):
            self.stand(*spot, facing)
            x, y, z = camera.position
            hx, hy = hero.x / TILE, hero.y / TILE
            self.assertGreater(math.hypot(x - hx, y - hy), 0.3)
            for step in range(1, 60):
                u = step / 60
                tx, ty, height = hx + (x - hx) * u, hy + (y - hy) * u, KNEES + (z - KNEES) * u
                if game._masonry(int(tx), int(ty)):
                    self.assertGreater(height, 1.368, (spot, facing, u))
        camera.tilt = -20.0                             # low shots come closer instead
        self.stand(8, 14)
        x, y, _z = camera.position
        self.assertFalse(game._masonry(int(x), int(y)))

    def test_through_his_eyes(self):
        game, camera, hero = self.game, self.camera, self.game.player
        game._set_camera_mode("first")
        self.assertEqual(camera.view, "eyes")
        x, y, z = camera.position
        self.assertLess(math.hypot(x - hero.x / TILE, y - hero.y / TILE), 0.1)
        self.assertEqual(z, EYES)
        self.drag(200, 0, frames=40)                    # he looks where the lens looks
        self.assertAlmostEqual(hero.facing[0], camera.forward[0], places=3)
        self.assertAlmostEqual(hero.facing[1], camera.forward[1], places=3)
        self.drag(0, 9000)
        self.assertEqual(camera.gaze, GAZE_MAX)
        camera.gaze = 5.0
        for key in ("", "katana", "greatsword", "longbow", "crossbow", "whip", "spear", "stone_gauntlet"):
            hero.weapon_key = key
            game.draw()

    def test_the_wheel_goes_in_and_out_of_his_head(self):
        game, camera = self.game, self.camera
        game._mouse_logical = lambda: (500, 300)        # not over the map
        for _ in range(20):
            game._wheel_zoom(1)
            if camera.mode == "first":
                break
        self.assertEqual(camera.mode, "first")
        game._wheel_zoom(-1)
        self.assertEqual((camera.mode, camera.base_distance), ("follow", MIN_DISTANCE))

    def test_one_points_at_bodies_not_at_the_floor_behind_them(self):
        game, camera = self.game, self.camera
        foe = make_monster("gnoll_brute", 19.5 * TILE, 13.6 * TILE, 3)
        game.level.entities.append(foe)
        for mode in ("follow", "first"):
            game._set_camera_mode(mode)
            self.stand(16, 14)
            for height in (0.1, 0.5, 0.9):
                spot = camera.project((foe.x / TILE, foe.y / TILE, height))
                self.assertEqual(game._world_at(spot[:2]), (foe.x, foe.y), (mode, height))
            floor = camera.project((21.5, 16.5, 0.0))
            world = game._world_at(floor[:2])
            self.assertAlmostEqual(world[0] / TILE, 21.5, delta=0.15)
            self.assertAlmostEqual(world[1] / TILE, 16.5, delta=0.15)
        sky = game._world_at((camera.center_x, 4))      # over the far wall: its foot
        self.assertIsNotNone(sky)
        self.assertLess(sky[0] / TILE, 24.05)

    def test_the_sky_is_a_direction_to_throw_in(self):
        game = self.game
        self.stand(16, 14)
        game._ground_under = lambda _pos: None
        self.assertIsNone(game._world_at((500, 4)))
        aim, ray = game._aim_at((500, 4)), self.camera.ray(*game._canvas_from_ui((500, 4)))[1]
        x, y = aim[0] - game.player.x, aim[1] - game.player.y
        self.assertAlmostEqual(math.hypot(x, y), 6 * TILE, places=3)
        self.assertGreater(x * ray[0] + y * ray[1], 0.0)

    def test_settings_keep_it_and_old_ones_start_afresh(self):
        game, camera = self.game, self.camera
        camera.tilt = 41.0
        camera.zoom_to(6.0)
        game.persist_settings()
        again = Game(seed=1)
        self.addCleanup(again.audio.shutdown)
        self.assertEqual((again.renderer.camera.tilt, again.renderer.camera.base_distance), (41.0, 6.0))
        data = dict(game._settings)
        from game.paths import load_settings, save_settings
        data = {key: value for key, value in load_settings().items() if key != "camera_tilt"}
        save_settings({**data, "camera_distance": 17.0, "camera_pitch": 70.0})
        fresh = Game(seed=1)
        self.addCleanup(fresh.audio.shutdown)
        self.assertEqual(fresh.renderer.camera.base_distance, FOLLOW_DISTANCE)

    def test_no_fixed_angles_in_the_menus(self):
        game = self.game
        game.show_menu = True
        game.draw()
        actions = {action for _rect, action in game.hud.game_menu_buttons}
        self.assertFalse(actions & {"pitch_up", "pitch_down"})
        self.assertIn("camera_toggle", actions)

    def test_tools_keep_the_classic_orbit(self):
        rig = CameraRig()
        self.assertEqual(rig.view, "orbit")
        self.assertEqual(rig.toggle_mode(), "free")
        self.camera.staged = True                       # cut scenes, the hero's end
        self.assertEqual(self.camera.view, "orbit")

    def test_the_picture_jumps_when_something_bursts(self):
        game = self.game
        foe = make_monster("crab", 18.5 * TILE, 14.5 * TILE, 3)
        foe.hp = 2
        game.level.entities.append(foe)
        moves = []
        game.engine.apply_damage(foe, 50, "physical", game.player, crit=True)
        self.assertGreater(game.engine.jolt[0], 0.3)
        left = game.engine.jolt[0]
        for _ in range(60):
            game.update(1 / 60)
            moves.append(game.engine.jolt[0])
        self.assertEqual(moves[-1], 0.0)
        self.assertLessEqual(moves[0], left)
        self.assertEqual(game.engine.jolt[1], gore.JOLT_PIXELS)


if __name__ == "__main__":
    unittest.main()
