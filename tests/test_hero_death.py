"""The death scene: gear on the eight tiles, ash, then the skull."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core.world import CHASM
from game.game import Game
from game.render3d import hero_death
from game.render3d.geometry import Mesh


class TestHeroDeath(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=4242)
        self.addCleanup(self.game.audio.shutdown)

    def die(self, kind="harcos"):
        game = self.game
        game.start_new_game(kind, seed=4242)
        game.transition = None
        game.player.inventory.pop("ankh", None)
        game.player.hp = 0
        game.player.alive = False
        game.update(1 / 30)
        return game.death_show

    def test_the_end_screen_waits_for_the_scene(self):
        show = self.die()
        self.assertEqual(self.game.state, "dead")
        self.assertIs(self.game.player.death_show, show)
        self.assertFalse(show.finished)
        zoomed = self.game.renderer.camera.base_distance
        for _ in range(int(hero_death.DURATION * 30) + 5):
            self.game.update(1 / 30)
        self.assertTrue(show.finished)
        self.game.start_new_game("harcos", seed=1)
        self.game.update(1 / 30)
        self.assertIsNone(self.game.death_show)
        self.assertGreaterEqual(self.game.renderer.camera.base_distance, zoomed)

    def test_a_key_or_click_skips_it_first(self):
        show = self.die()
        # The key or click of the last fight must not swallow the scene.
        self.assertTrue(self.game._skip_death_show(click=True))
        self.assertFalse(show.finished)
        show.time = hero_death.KEY_SKIPS_AFTER
        self.game._skip_death_show(click=True)
        self.assertFalse(show.finished)
        self.assertTrue(self.game._skip_death_show())
        self.assertTrue(show.finished)
        self.assertFalse(self.game._skip_death_show())

    def test_gear_lands_on_free_tiles_around_the_hero(self):
        for kind in ("harcos", "koborlo", "varazslo", "zsivany"):
            show = self.die(kind)
            player, level = self.game.player, self.game.level
            tx, ty = int(player.x // TILE), int(player.y // TILE)
            self.assertEqual(show.gear[0][0], player.weapon_key)
            self.assertIn(player.armor_key, [entry[0] for entry in show.gear])
            self.assertLessEqual(len(show.gear), 8)
            tiles = [(int(x), int(y)) for _key, x, y, _start, _falls in show.gear]
            around = [tile for tile in tiles if tile != (tx, ty)]
            self.assertEqual(len(around), len(set(around)))
            for x, y in around:
                self.assertLessEqual(max(abs(x - tx), abs(y - ty)), 1)
                self.assertFalse(level.is_solid_tile(x, y))
            # A show only: the level's own loot is untouched.
            self.assertFalse(any(item.key == player.armor_key and item.dropped
                                 for item in level.items))

    def test_gear_falls_into_a_chasm(self):
        self.die()
        player, level = self.game.player, self.game.level
        tx, ty = int(player.x // TILE), int(player.y // TILE)
        for dx, dy in hero_death._AROUND:
            level.tiles[ty + dy][tx + dx] = CHASM
        show = hero_death.HeroDeath(player, level)
        self.assertTrue(all(entry[4] for entry in show.gear))
        surface = pygame.Surface((64, 64))
        self.game.player.death_show = show
        for moment in (0.3, 0.9, 1.6, 4.0):
            show.time = moment
            self.game.renderer.draw(surface, level, self.game.engine, player)

    def test_only_a_few_potions_are_dropped(self):
        self.die()
        player = self.game.player
        for key in sorted(hero_death.POTION_KEYS)[:9]:
            player.inventory[key] = 2
        show = hero_death.HeroDeath(player, self.game.level)
        dropped = [entry[0] for entry in show.gear if entry[0] in hero_death.POTION_KEYS]
        self.assertEqual(len(dropped), hero_death.MAX_POTIONS)

    def test_every_moment_can_be_drawn_and_only_the_skull_remains(self):
        show = self.die("varazslo")
        renderer, player = self.game.renderer, self.game.player
        camera = renderer.camera
        surface = pygame.Surface((camera.view_w, camera.view_h))
        for moment in (0.0, 0.3, 0.9, 1.6, 2.4, 3.0, 3.5, 3.8, 4.6, 6.0):
            show.time = moment
            renderer.draw(surface, self.game.level, self.game.engine, player)
        self.assertTrue(all((part[3] < 3.9).all() for part in show._parts.values()))
        self.assertIsInstance(hero_death.skull_mesh(), Mesh)

    def test_hands_go_before_the_body(self):
        show = self.die()
        surface = pygame.Surface((64, 64))
        self.game.renderer.draw(surface, self.game.level, self.game.engine, self.game.player)
        first = {name: float(part[3].mean()) for name, part in show._parts.items()}
        self.assertLess(first["arm_r"], first["arm_l"])
        self.assertLess(first["arm_l"], first["leg_r"])
        self.assertLess(first["leg_l"], first["torso"])


if __name__ == "__main__":
    unittest.main()
