"""Tests for the XP tables, kill counter and level-up star effect."""

from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from game.bosses.dm300 import DM300, Crystal
from game.bosses.dwarf_king import DwarfKing
from game.bosses.goo import Goo
from game.bosses.tengu import Tengu
from game.bosses.yog_dzewa import SoiledFist, YogDzewa
from game.core.dice_and_rules import (
    LEVEL_XP,
    LEVEL_XP_PER_LEVEL,
    MAX_LEVEL,
    DiceRoller,
    level_for_xp,
    xp_for_next_level,
    xp_to_next_level,
)
from game.core.player import Player
from game.core.save_txt import apply_save, read_save, save_game
from game.data.bestiary import (ENEMY_XP, TEMPLATES, make_mimic, make_monster,
                                maybe_rare_variant)
from game.game import Game


def _fresh_engine(hero_class: str = "harcos"):
    game = Game(seed=123)
    game.start_new_game(hero_class, seed=123)
    return game


class TestLevelXpTable(unittest.TestCase):
    def test_per_level_steps_follow_five_plus_level_times_five(self):
        self.assertEqual(MAX_LEVEL, 30)
        self.assertEqual(len(LEVEL_XP), 30)
        self.assertEqual(len(LEVEL_XP_PER_LEVEL), 29)
        for level in range(1, 30):
            self.assertEqual(xp_for_next_level(level), 5 + level * 5, level)
            self.assertEqual(LEVEL_XP_PER_LEVEL[level - 1], 5 + level * 5)
        self.assertIsNone(xp_for_next_level(30))
        self.assertEqual(LEVEL_XP_PER_LEVEL[0], 10)
        self.assertEqual(LEVEL_XP_PER_LEVEL[-1], 150)

    def test_cumulative_thresholds_cover_levels_1_to_30(self):
        expected = 0
        self.assertEqual(level_for_xp(0), 1)
        self.assertEqual(LEVEL_XP[0], 0)
        for level in range(1, 30):
            step = 5 + level * 5
            self.assertEqual(level_for_xp(expected + step - 1), level)
            expected += step
            self.assertEqual(LEVEL_XP[level], expected)
            self.assertEqual(level_for_xp(expected), level + 1)
        self.assertEqual(expected, sum(5 + lvl * 5 for lvl in range(1, 30)))
        self.assertEqual(level_for_xp(999999), 30)
        self.assertIsNone(xp_to_next_level(expected, 30))
        self.assertEqual(xp_to_next_level(0, 1), 10)
        self.assertEqual(xp_to_next_level(10, 2), 15)

    def test_leveling_up_steps_one_level_at_a_time(self):
        roller = DiceRoller(7)
        player = Player(0, 0, "harcos")
        # 10 + 15 + 20 = 45 XP reaches level 4 through three steps.
        player.gain_xp(45, roller)
        self.assertEqual(player.level, 4)
        self.assertEqual(player.xp, 45)
        self.assertEqual(player.max_stamina, 50 + 10 * 3)
        # One more XP does not skip: level 5 needs 25 more.
        player.gain_xp(24, roller)
        self.assertEqual(player.level, 4)
        player.gain_xp(1, roller)
        self.assertEqual(player.level, 5)


class TestEnemyXpTable(unittest.TestCase):
    def test_named_wiki_values(self):
        expected = {
            "rat": 1, "gnoll": 2, "crab": 3, "swarm_of_flies": 4,
            "goo_boss": 8, "skeleton": 5, "crazy_thief": 5,
            "crazy_bandit": 5, "dm100": 6, "tengu_boss": 12,
            "gnoll_shaman": 6, "gnoll_brute": 8, "cave_spinner": 9,
            "dm300_boss": 30, "elemental_fire": 10, "dwarf_monk": 11,
            "dwarf_warlock": 12, "golem": 12, "succubus": 12,
            "evil_eye": 13, "scorpio": 14, "acidic_scorpio": 14,
            "yog_dzewa": 0,
        }
        for key, xp in expected.items():
            if key == "goo_boss":
                self.assertEqual(Goo(0, 0).xp, xp)
            elif key == "tengu_boss":
                self.assertEqual(Tengu(0, 0).xp, xp)
            elif key == "dm300_boss":
                self.assertEqual(DM300(0, 0).xp, xp)
            elif key == "yog_dzewa":
                self.assertEqual(YogDzewa(0, 0).xp, xp)
            else:
                self.assertEqual(TEMPLATES[key].xp, xp, key)

    def test_all_templates_have_fixed_table_xp(self):
        self.assertEqual(set(ENEMY_XP), set(TEMPLATES))
        for key, template in TEMPLATES.items():
            self.assertIn(key, ENEMY_XP)
            self.assertEqual(template.xp, ENEMY_XP[key], key)
            self.assertEqual(make_monster(key, 0, 0, 1).xp, ENEMY_XP[key], key)
            self.assertEqual(make_monster(key, 0, 0, 20).xp, ENEMY_XP[key], key)
            self.assertEqual(make_monster(key, 0, 0, 20, elite=True).xp,
                             ENEMY_XP[key], key)
            rare = maybe_rare_variant(make_monster(key, 0, 0, 1),
                                     random.Random(1), chance=1.0)
            self.assertEqual(rare.xp, ENEMY_XP[key], key)
        self.assertEqual(make_mimic(0, 0, 1).xp, ENEMY_XP["mimic"])
        self.assertEqual(make_mimic(0, 0, 20).xp, ENEMY_XP["mimic"])

    def test_bosses_and_minions(self):
        self.assertEqual(Goo(0, 0).xp, 8)
        self.assertEqual(Tengu(0, 0).xp, 12)
        self.assertEqual(DM300(0, 0).xp, 30)
        self.assertEqual(Crystal(0, 0).xp, 0)
        self.assertEqual(DwarfKing(0, 0).xp, 20)
        self.assertEqual(YogDzewa(0, 0).xp, 0)
        self.assertEqual(SoiledFist(0, 0).xp, 12)


class TestKillCounter(unittest.TestCase):
    def test_every_enemy_defeat_adds_exactly_one(self):
        game = _fresh_engine()
        engine = game.engine
        level = game.level
        engine.level.entities = [game.player]
        # Normal enemy, zero-XP enemy (Yog-Dzewa) and a damage-over-time kill.
        rat = make_monster("rat", game.player.x + 32, game.player.y, 1)
        yog = YogDzewa(game.player.x - 64, game.player.y)
        golem = make_monster("golem", game.player.x, game.player.y + 32, 10)
        for enemy in (rat, yog, golem):
            enemy.no_ai = True
            level.entities.append(enemy)
        self.assertEqual(engine.kills, 0)
        engine.apply_damage(rat, 999, "physical", game.player)
        self.assertEqual(engine.kills, 1)
        self.assertEqual(game.player.total_kills, 1)
        yog.hp, yog.phase = 90, 5           # its three fists are gone
        engine.apply_damage(yog, 9999, "physical", game.player)
        self.assertEqual(engine.kills, 2)
        self.assertEqual(game.player.total_kills, 2)
        # No direct source: a lingering ground effect still counts the kill.
        engine.apply_damage(golem, 999, "acid", None)
        self.assertEqual(engine.kills, 3)
        self.assertEqual(game.player.total_kills, 3)
        # Killing the hero does not add to the enemy kill counter.
        engine.apply_damage(game.player, 99999, "physical", rat)
        self.assertEqual(engine.kills, 3)

    def test_kill_counter_is_one_value_on_the_hero(self):
        game = _fresh_engine()
        game.engine.kills = 7
        self.assertEqual(game.player.total_kills, 7)
        self.assertEqual(game.engine.kills, 7)

    def test_kills_survive_floor_change_and_save_load(self):
        game = _fresh_engine()
        engine = game.engine
        engine.level.entities = [game.player]
        for index in range(3):
            enemy = make_monster("rat", game.player.x + 32 + index, game.player.y, 1)
            enemy.no_ai = True
            engine.level.entities.append(enemy)
            engine.apply_damage(enemy, 999, "physical", game.player)
        self.assertEqual(engine.kills, 3)
        game.load_floor(2, intro=False)
        self.assertEqual(game.player.total_kills, 3)
        self.assertEqual(game.engine.kills, 3)
        game.engine.level.entities = [game.player]
        bat = make_monster("bat", game.player.x + 32, game.player.y, 2)
        bat.no_ai = True
        game.engine.level.entities.append(bat)
        game.engine.apply_damage(bat, 999, "physical", game.player)
        self.assertEqual(game.engine.kills, 4)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(game, slot=1, directory=Path(tmp))
            data = read_save(path)
            self.assertEqual(data.kills, 4)
            other = Game(seed=1)
            other.start_new_game("harcos", seed=1)
            apply_save(other, data)
            self.assertEqual(other.player.total_kills, 4)
            self.assertEqual(other.engine.kills, 4)


class TestLevelUpStar(unittest.TestCase):
    def test_kill_that_levels_up_spawns_two_second_star_at_hero(self):
        game = _fresh_engine()
        engine = game.engine
        level = game.level
        level.entities = [game.player]
        game.player.xp = 9
        game.player.level = 1
        game.player.x, game.player.y = 256.0, 320.0
        self.assertEqual(engine.level_up_fx, [])
        rat = make_monster("rat", 300.0, 320.0, 1)
        rat.no_ai = True
        level.entities.append(rat)
        engine.apply_damage(rat, 999, "physical", game.player)
        self.assertEqual(game.player.level, 2)
        self.assertEqual(len(engine.level_up_fx), 1)
        star = engine.level_up_fx[0]
        self.assertEqual((star["x"], star["y"]), (256.0, 320.0))
        self.assertEqual(star["life"], 2.0)
        engine._update_level_up_fx(1.5)
        self.assertEqual(len(engine.level_up_fx), 1)
        self.assertAlmostEqual(star["age"], 1.5)
        engine._update_level_up_fx(0.6)
        self.assertEqual(engine.level_up_fx, [])

    def test_non_leveling_kill_spawns_no_star(self):
        game = _fresh_engine()
        engine = game.engine
        engine.level.entities = [game.player]
        rat = make_monster("rat", game.player.x + 32, game.player.y, 1)
        rat.no_ai = True
        engine.level.entities.append(rat)
        engine.apply_damage(rat, 999, "physical", game.player)
        self.assertEqual(game.player.level, 1)
        self.assertEqual(engine.level_up_fx, [])


if __name__ == "__main__":
    unittest.main()
