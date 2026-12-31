"""The curse of the amulet: kills, stages, boss floors and the save."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from game.config import TILE
from game.core import amulet
from game.core.save_txt import load_game_file, save_game
from game.data.bestiary import make_monster
from tests.test_amulet import AmuletCase


class TestCurse(AmuletCase):
    def test_three_kills_keep_it_asleep_and_fewer_feed_it(self):
        game = self.fresh(24, stage=0)
        for foe in self.foes(game)[:3]:
            foe.hp, foe.alive = 0, False
            foe.revive_count = 1                            # a ghoul stays down
            game.engine._on_death(foe, game.player)
        self.assertEqual(amulet.left_to_kill(game.player, 24), 0)
        game._use_stairs("up")
        self.assertEqual((game.floor, game.player.ascent.stage), (23, 0))
        for floor, stage in ((22, 1), (21, 2), (20, 3), (19, 3)):
            game._use_stairs("up")
            self.assertEqual((game.floor, game.player.ascent.stage), (floor, stage))

    def test_a_floor_is_judged_once(self):
        game = self.fresh(23, stage=0)
        game._use_stairs("up")
        game._use_stairs("down")
        game._use_stairs("up")
        self.assertEqual(game.player.ascent.stage, 1)

    def test_every_floor_offers_enough_enemies(self):
        game = self.fresh(12)
        game.level.entities[:] = [game.player]
        game.player.add_item(amulet.KEY)
        amulet.begin(game.player)
        for floor in (12, 7, 1):
            game.load_floor(floor)
            self.assertGreaterEqual(len(self.foes(game)), 6, floor)

    def test_stages(self):
        speeds = {}
        for stage in range(4):
            game = self.fresh(3, stage=stage)
            player = game.player
            game.level.entities[:] = [player]
            near = make_monster("rat", player.x + 20 * TILE, player.y, 3)
            far = make_monster("rat", player.x + 60 * TILE, player.y, 3)
            base = near.max_hp, near.damage_scale
            game.level.entities += [near, far]
            player.ascent.call_timer = 0.0
            for _ in range(5):
                amulet.tick(game.engine, 1.0)
                player.ascent.call_timer = 0.0
            speeds[stage] = player.curse_speed, near.curse_speed
            factor = 10.0 if stage else 1.0
            self.assertEqual(near.max_hp, base[0] * factor)
            self.assertAlmostEqual(near.damage_scale, base[1] * factor)
            self.assertEqual(bool(getattr(near, "provoked", False)), stage > 0, stage)
            self.assertEqual(bool(getattr(far, "provoked", False)), stage > 1, stage)
            lost = 5000 - player.hp
            self.assertTrue(5 <= lost <= 10 if stage == 3 else lost == 0, (stage, lost))
        self.assertEqual(speeds, {0: (1.0, 1.0), 1: (1.0, 1.0), 2: (0.8, 1.2), 3: (0.5, 1.35)})

    def test_every_common_enemy_has_a_factor(self):
        from game.data.zones import ZONES
        for zone in ZONES:
            for key, _weight in zone.monsters:
                if key != "demon":
                    self.assertIn(key, amulet.POWER)

    def test_boss_floors_refresh_once_and_hold_the_curse(self):
        game = self.fresh(21, stage=3)
        player = game.player
        player.hp, player.hunger = 7, 9999.0
        game._use_stairs("up")
        self.assertEqual((game.floor, player.hp, player.hunger), (20, player.max_hp, 0.0))
        for _ in range(3):
            amulet.tick(game.engine, 1.0)
        self.assertEqual((player.hp, player.curse_speed), (player.max_hp, 1.0))
        game._use_stairs("up")
        self.assertEqual((game.floor, player.ascent.stage, player.curse_speed), (19, 3, 0.5))
        player.hp = 7
        game.load_floor(20)
        self.assertLess(player.hp, player.max_hp)           # the second visit gives nothing

    def test_save_keeps_the_climb(self):
        game = self.fresh(22, stage=2)
        game.player.ascent.kills[22] = 2
        game.player.ascent.settled |= {24, 23}
        wounded = self.foes(game)[0]
        wounded.hp = wounded.max_hp // 2
        uid, share = wounded.uid, wounded.hp / wounded.max_hp
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, directory=Path(folder))
            game.start_new_game("harcos", seed=6)
            self.assertIsNone(game.player.ascent)
            load_game_file(game, path)
        ascent = game.player.ascent
        self.assertEqual((ascent.stage, ascent.kills[22], ascent.settled), (2, 2, {23, 24}))
        again = next(e for e in game.level.entities if getattr(e, "uid", None) == uid)
        self.assertAlmostEqual(again.hp / again.max_hp, share, delta=0.03)

    def test_damaged_save_text_is_ignored(self):
        for text in ("", "x", "1|2", "9|a:b,3:1|x,4|5"):
            ascent = amulet.Ascent.from_text(text)
            if ascent is not None:
                self.assertEqual((ascent.stage, ascent.kills, ascent.settled), (3, {3: 1}, {4}))


if __name__ == "__main__":
    unittest.main()
