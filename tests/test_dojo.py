"""The dojo: undying dummies, a free and endless shop, a measuring board."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.game import Game  # noqa: E402
from game.ui.dojo import WINDOW, Board  # noqa: E402


class TestDojo(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=1)
        self.game.start_dojo()
        self.dojo = self.game.viewer

    def test_dummies_take_real_damage_but_never_fall_or_give_xp(self):
        game = self.game
        for dummy in self.dojo.dummies:
            for _ in range(30):
                game.engine.apply_damage(dummy, 90, "physical", game.player)
            self.assertTrue(dummy.alive)
            self.assertGreater(dummy.hp, 0)
        game.update(0.05)
        self.assertEqual(self.dojo.board.count, 30 * len(self.dojo.dummies))
        self.assertEqual(self.dojo.board.best, 90)
        self.assertEqual(game.player.xp, 0)
        for _ in range(90):
            game.update(0.05)
        self.assertTrue(all(dummy.hp == dummy.max_hp for dummy in self.dojo.dummies))

    def test_shop_is_free_endless_and_says_so(self):
        game = self.game
        game._open_shop_counter()
        shown = []
        from game.ui import theme
        original = theme.text
        theme.text = lambda surface, message, *a, **k: (
            shown.append(str(message)), original(surface, message, *a, **k))[1]
        try:
            game.draw()
        finally:
            theme.text = original
        self.assertIn("Ingyen", shown)
        self.assertFalse([text for text in shown if text == "0 ar."])
        offered = {entry["key"] for entry in game.level.shop["stock"]}
        self.assertLessEqual(set(WEAPONS), offered)
        index = next(i for i, entry in enumerate(game.level.shop["stock"])
                     if entry["key"] == "greataxe")
        gold = game.player.gold
        self.assertTrue(game._shop_buy(index))
        game._close_shop(log=False)
        game.update(0.05)
        self.assertTrue(game._shop_buy(index))
        self.assertEqual(game.player.gold, gold)
        self.assertEqual(game.player.item_count("greataxe"), 2)

    def test_keys(self):
        game, dojo = self.game, self.dojo
        self.assertTrue(dojo.handle_key(pygame.K_u))
        self.assertTrue(game.player.weapon_key.endswith("+1"))
        base = [dummy.ac for dummy in dojo.dummies]
        dojo.handle_key(pygame.K_n)
        self.assertEqual([dummy.ac for dummy in dojo.dummies], [ac - 4 for ac in base])
        for expected in ("koborlo", "varazslo", "zsivany", "harcos"):
            game.viewer.handle_key(pygame.K_v)
            self.assertEqual(game.player.hero_class, expected)
        self.assertTrue(game.viewer_active)

    def test_everyone_stands_on_the_floor_and_the_hero_can_reach_them(self):
        level = self.game.level
        for entity in level.entities:
            self.assertTrue(level.can_stand(entity.x, entity.y, 8), entity.name)
        kx, ky = level.shop["keeper"]
        self.assertTrue(level.can_stand(kx, ky, 8))
        self.game.draw()

    def test_board_average(self):
        board = Board()
        for _ in range(20):
            board.add(10)
            board.tick(0.5)
        self.assertAlmostEqual(board.dps, 20.0, delta=2.5)
        board.tick(WINDOW + 1)
        self.assertEqual(board.dps, 0.0)
        self.assertEqual(board.total, 200)


if __name__ == "__main__":
    unittest.main()
