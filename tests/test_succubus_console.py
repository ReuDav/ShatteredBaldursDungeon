"""Succubus blink/charm rules and the developer command tab."""

import random
import unittest
from unittest import mock

from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dev_console import DevConsole, item_name, resolve_item, run_command
from game.core.entities import Monster
from game.core.player import Player
from game.core.world import FLOOR, WALL, Level
from game.data.bestiary import make_monster
from game.data.zones import zone_for


def open_level():
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(seed=11):
    level = open_level()
    player = Player(*level.start)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


class CharmRandom(random.Random):
    """Every charm roll lands; other calls still use the real generator."""

    def random(self):
        return 0.0


class TestSuccubusBlink(unittest.TestCase):
    def test_a_succubus_four_tiles_away_blinks_next_to_the_hero(self):
        level, player, engine = fresh_engine()
        demoness = make_monster("succubus", player.x + 4 * TILE, player.y, 1)
        level.entities.append(demoness)
        engine.update(0.05)
        self.assertLessEqual(demoness.distance_tiles(player), 2.0)
        self.assertAlmostEqual(demoness.blink_timer, 10.0, places=2)
        self.assertTrue(any("teleportál" in entry.text for entry in engine.log.entries))

    def test_the_blink_waits_for_its_ten_second_clock(self):
        level, player, engine = fresh_engine()
        demoness = make_monster("succubus", player.x + 4 * TILE, player.y, 1)
        level.entities.append(demoness)
        engine.update(0.05)
        self.assertAlmostEqual(demoness.blink_timer, 10.0, places=2)
        demoness.x = player.x + 4 * TILE
        engine.update(0.05)
        self.assertAlmostEqual(demoness.blink_timer, 10.0 - 0.05, places=2)

    def test_a_far_succubus_does_not_blink(self):
        level, player, engine = fresh_engine()
        demoness = make_monster("succubus", player.x + 9 * TILE, player.y, 1)
        level.entities.append(demoness)
        engine.update(0.05)
        self.assertGreaterEqual(demoness.distance_tiles(player), 8.0)

    def test_the_blink_has_one_charm_in_three_and_blocks_only_that_melee(self):
        level, player, engine = fresh_engine()
        engine.rng = CharmRandom(11)
        demoness = make_monster("succubus", player.x + 4 * TILE, player.y, 1)
        level.entities.append(demoness)
        engine.update(0.05)
        self.assertGreater(demoness.charm_timer, 0.0)
        self.assertTrue(player.statuses.has("charm"))

        player.attack_cooldown = 0.0
        self.assertFalse(engine.player_attack(demoness))
        self.assertIsNone(player.pending)
        self.assertTrue(any("Elcsábítva" in entry.text for entry in engine.log.entries))

        dummy = Monster(player.x - 12, player.y, name="Bábu", team="enemy",
                        max_hp=50, ac=10, thac0=20, attack=None,
                        ai_kind="stationary", sprite="dummy")
        level.entities.append(dummy)
        player.attack_cooldown = 0.0
        self.assertTrue(engine.player_attack(dummy))

    def test_the_melee_block_lifts_with_the_charm(self):
        level, player, engine = fresh_engine()
        demoness = make_monster("succubus", player.x + 12, player.y, 1)
        demoness.charm_timer = 0.0
        level.entities.append(demoness)
        player.attack_cooldown = 0.0
        self.assertTrue(engine.player_attack(demoness))


class FakeResult:
    hit = False
    crit = False

    def describe(self, attacker, target):
        return f"{attacker} tamad {target}-ra: MELLE"


class TestGodModeRules(unittest.TestCase):
    def test_a_thrown_weapon_stays_in_the_pack(self):
        level, player, engine = fresh_engine()
        player.godmode = True
        player.add_item("dart", 2)
        before = player.item_count("dart")
        self.assertTrue(engine.throw_weapon("dart", (player.x + 2 * TILE, player.y)))
        self.assertEqual(player.item_count("dart"), before)
        for _ in range(60):
            engine.update(0.02)
        self.assertEqual(player.item_count("dart"), before)
        self.assertEqual(player.thrown_uses.get("dart"), 6)

    def test_no_enemy_can_dodge_a_godmode_blow(self):
        level, player, engine = fresh_engine()
        target = Monster(player.x + 12, player.y, name="Cel", team="enemy",
                         max_hp=50, ac=10, thac0=20, attack=None,
                         ai_kind="stationary", sprite="dummy")
        level.entities.append(target)
        player.godmode = True
        with mock.patch("game.core.combat_engine.attack_roll",
                        return_value=FakeResult()):
            engine._melee_attack(player, target, player.attack_style())
        self.assertFalse(target.alive)

    def test_the_hero_never_drops_below_max_hp(self):
        level, player, engine = fresh_engine()
        player.godmode = True
        player.hp = player.max_hp
        engine.apply_damage(player, 25, "physical", None)
        self.assertEqual(player.hp, player.max_hp)


class FakeGame:
    def __init__(self):
        self.player = Player(0, 0)
        self.log = CombatLog()
        self.floor = 1
        self.console = DevConsole()
        self.godmode = False
        self.paused = False

    def load_floor(self, floor):
        self.floor = max(1, min(26, int(floor)))

    def _toggle_godmode(self):
        self.godmode = not self.godmode


class TestDevConsole(unittest.TestCase):
    def test_add_and_remove_take_a_count(self):
        game = FakeGame()
        before = game.player.item_count("heal_potion")
        run_command(game, "add heal_potion 2")
        self.assertEqual(game.player.item_count("heal_potion"), before + 2)
        run_command(game, "remove heal_potion 1")
        self.assertEqual(game.player.item_count("heal_potion"), before + 1)

    def test_an_item_name_also_resolves(self):
        game = FakeGame()
        name = item_name("heal_potion")
        self.assertEqual(resolve_item(name, game.player), "heal_potion")
        run_command(game, f"add {name}")
        self.assertGreaterEqual(game.player.item_count("heal_potion"), 1)

    def test_set_changes_hp_stamina_and_gold(self):
        game = FakeGame()
        run_command(game, "set hp 7")
        self.assertEqual(game.player.hp, 7)
        run_command(game, "set stamina 3")
        self.assertEqual(int(game.player.stamina), 3)
        run_command(game, "set gold 250")
        self.assertEqual(game.player.gold, 250)
        run_command(game, "set hp 99999")
        self.assertEqual(game.player.hp, game.player.max_hp)

    def test_goto_clamps_to_the_twenty_six_floors(self):
        game = FakeGame()
        run_command(game, "goto 5")
        self.assertEqual(game.floor, 5)
        run_command(game, "goto 99")
        self.assertEqual(game.floor, 26)

    def test_godmode_toggles_and_help_lists_commands(self):
        game = FakeGame()
        run_command(game, "godmode")
        self.assertTrue(game.godmode)
        self.assertIn("add", run_command(game, "help"))

    def test_tab_completes_commands_and_item_names(self):
        console = DevConsole(buffer="go")
        self.assertIn("goto", console.suggestions())
        console.complete()
        self.assertEqual(console.buffer, "goto")
        console = DevConsole(buffer="add heal_")
        self.assertIn("heal_potion", console.suggestions())
        console.complete()
        self.assertEqual(console.buffer, "add heal_potion")

    def test_history_walks_back_and_forth(self):
        console = DevConsole()
        console.buffer = "help"
        console.submit(FakeGame())
        console.previous()
        self.assertEqual(console.buffer, "help")
        console.next_history()
        self.assertEqual(console.buffer, "")


if __name__ == "__main__":
    unittest.main()
