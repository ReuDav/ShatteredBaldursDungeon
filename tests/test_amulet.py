"""Yendor's amulet: the hall below the eye, the cursed climb and the ending."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core import amulet, amulet_hall, dev_console
from game.core.dungeon_generator import DungeonGenerator
from game.core.pathfinding import find_path
from game.core.save_txt import save_block_reason
from game.core.world import CHASM, FLOOR, WALL
from game.game import Game
from game.ui.ending import SCENES, Ending


class AmuletCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.game = Game(seed=5)
        cls.game.audio.muted = True

    @classmethod
    def tearDownClass(cls) -> None:
        cls.game.audio.shutdown()

    def fresh(self, floor: int = 0, stage: int | None = None):
        game = self.game
        game.start_new_game("harcos", seed=5)
        game.player.max_hp = game.player.hp = 5000
        if stage is not None:
            game.player.add_item(amulet.KEY)
            amulet.begin(game.player).stage = stage
        if floor:
            game.load_floor(floor)
        game.transition = None
        return game

    @staticmethod
    def foes(game):
        return [e for e in game.level.entities if amulet._is_foe(e)]


class TestHall(AmuletCase):
    def test_wall_behind_the_eye_opens_only_when_it_dies(self):
        for seed in (1, 5, 77):
            level = DungeonGenerator(seed).generate(26)
            self.assertEqual(level.tile(*level.exit_wall), WALL, seed)
            self.assertGreater(level.exit_wall[1] * TILE, level.boss.y)     # far side of the eye
            level.unlock_exit()
            self.assertEqual(level.tile(*level.exit_wall), FLOOR)
            self.assertTrue(find_path(level, *level.start, *level.stairs, 11))

    def test_yog_death_leads_down_to_the_hall(self):
        game = self.fresh(26)
        boss, player = game.level.boss, game.player
        game.level.entities[:] = [player, boss]
        boss.hp, boss.alive = 0, False
        game.engine._on_death(boss, player)
        game.update(1 / 30)
        self.assertEqual(game.state, "playing")             # no end screen any more
        self.assertTrue(game.final_boss_defeated)
        game._transition_cooldown = 0.0
        player.x, player.y = game.level.stairs
        game.update(1 / 30)
        self.assertEqual(game.floor, amulet.HALL)

    def test_long_bridge_over_the_void(self):
        level = DungeonGenerator(9).generate(amulet.HALL)
        self.assertEqual([item.key for item in level.items], [amulet.KEY])
        self.assertEqual([e for e in level.entities if not e.is_player], [])
        path = amulet_hall.PATH
        self.assertGreaterEqual(path.h, 36)
        for ty in range(path.y, path.y + path.h):
            self.assertEqual(level.tile(path.x - 1, ty), CHASM)
            self.assertEqual(level.tile(path.x + path.w, ty), CHASM)
        self.assertTrue(find_path(level, *level.start, *amulet_hall.middle(amulet_hall.AMULET_TILE), 11))

    def take(self):
        game = self.fresh(amulet.HALL)
        game.player.x, game.player.y = amulet_hall.middle(amulet_hall.AMULET_TILE)
        game.update(1 / 30)
        return game

    def test_two_answers(self):
        game = self.take()
        self.assertEqual([action for action, _ in game.popup["buttons"]], ["climb", "end"])
        game.draw()
        game._popup_choice("end")
        self.assertEqual(game.state, "victory")
        game = self.take()
        game._on_key(pygame.K_ESCAPE)                       # a hasty key never ends the run
        self.assertEqual(game.state, "playing")
        self.assertIsNotNone(game.player.ascent)

    def test_it_cannot_be_put_down_or_lost(self):
        game = self.take()
        game._popup_choice("climb")
        self.assertFalse(game._drop_item("consumable", amulet.KEY))
        self.assertFalse(game._shop_sell(amulet.KEY))
        game.player.add_item("ankh")
        game.player.hp, game.player.alive = 0, False
        self.assertTrue(game._try_ankh_revival())
        self.assertEqual(game.player.item_count(amulet.KEY), 1)
        self.assertNotIn(amulet.KEY, [key for bag in game.level.backpacks for key in bag.items])


class TestEnding(AmuletCase):
    def test_surface_with_the_amulet_plays_the_scenes(self):
        game = self.fresh(1, stage=0)
        game.final_boss_defeated = True
        game._use_stairs("up")
        self.assertEqual(game.state, "ending")
        self.assertIsNotNone(save_block_reason(game))
        seen = []
        for _ in range(int(sum(seconds for _n, seconds, _c in SCENES) * 20) + 80):
            if game.state == "ending" and game.ending.scene not in seen:
                seen.append(game.ending.scene)
                game.draw()
            game.update(1 / 20)
        self.assertEqual(seen, ["dawn", "stones", "road", "hall", "feast"])
        self.assertEqual(game.state, "crowned")
        game.draw()
        self.assertEqual({action for _rect, action in game.hud.end_screen_buttons}, {"new_game", "exit"})
        game.to_main_menu()
        self.assertIsNone(game.ending)

    def test_every_class_has_its_figure(self):
        from game.data.classes import CLASS_ORDER
        from game.ui.ending_people import HEROES
        self.assertEqual(set(CLASS_ORDER), set(HEROES))

    def test_space_skips_scene_by_scene(self):
        show = Ending("varazslo")
        surface = pygame.Surface((640, 360))
        for _ in SCENES:
            show.press()                                    # still fading in: ignored
            for _ in range(25):
                show.update(0.05)
            show.draw(surface)
            show.press()
        self.assertTrue(show.done)

    def test_console_commands(self):
        game = self.fresh(8)
        self.assertIn("piros", dev_console.run_command(game, "amulet 3"))
        self.assertEqual(game.player.ascent.stage, 3)
        self.assertIn("Használat", dev_console.run_command(game, "amulet 9"))
        dev_console.run_command(game, "ending")
        self.assertEqual(game.state, "ending")


class TestModels(unittest.TestCase):
    def test_every_design(self):
        from game.render3d import amulet_models
        self.assertEqual(sorted(amulet_models.DESIGNS), [1, 2, 3, 4])
        self.assertIn(amulet_models.CHOSEN, amulet_models.DESIGNS)
        for build in amulet_models.DESIGNS.values():
            for color in ((92, 214, 112), (236, 58, 48)):
                self.assertGreater(len(build(color).faces), 300)


if __name__ == "__main__":
    unittest.main()
