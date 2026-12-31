"""The command tab: typing, searching, stepping, and every tester's command."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core.dev_console import DevConsole, resolve_item, run_command
from game.core.dice_and_rules import LEVEL_XP
from game.core.save_txt import load_game_file, save_game
from game.data.classes import SUBCLASSES
from game.data.items import item_name
from game.data.talents import SUBCLASS_TIER, TALENTS, TIER_LEVELS, available_talents, earned_points
from game.game import Game


def key(game, code, char="", up=True):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=code, unicode=char, mod=0))
    if up:
        pygame.event.post(pygame.event.Event(pygame.KEYUP, key=code, mod=0))
    game.handle_events()


def write(game, line):
    for char in line:
        key(game, pygame.key.key_code(char) if char != " " else pygame.K_SPACE, char)
    key(game, pygame.K_RETURN, "\r")


class Tab(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=91)
        pygame.event.clear()
        self.addCleanup(self.game.audio.shutdown)
        self.start("harcos")

    def start(self, kind, floor=1):
        game = self.game
        game.start_new_game(kind, seed=91)
        if floor != 1:
            game.load_floor(floor, intro=False)
        game.transition = game.cutscene = game.popup = None
        game.mode = "playing"
        return game

    def run_line(self, line):
        return run_command(self.game, line)


class TestTyping(Tab):
    def test_goto_ten_and_twenty_can_be_typed(self):
        game = self.game
        for floor in (10, 20):
            game.transition = None
            key(game, pygame.K_0, "0", up=False)
            self.assertTrue(game.show_console)
            game._console_key(pygame.K_0, "0")          # auto-repeat of the held key
            self.assertEqual(game.console.buffer, "")
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=pygame.K_0, mod=0))
            game.handle_events()
            write(game, f"goto {floor}")
            self.assertEqual(game.floor, floor)
            game.close_console()

    def test_the_keypad_types_a_zero_too(self):
        game = self.game
        game.open_console()
        game._console_key(pygame.K_KP_0, "0")
        self.assertEqual(game.console.buffer, "0")

    def test_long_answers_can_be_paged(self):
        game = self.game
        game.open_console()
        game.console.buffer = "help"
        game.console.submit(game)
        top = game.console.rows()
        self.assertIn("Tab", top[0])
        for _ in range(4):
            game._console_key(pygame.K_PAGEDOWN)
        self.assertIn("clear", game.console.rows()[-1])
        for _ in range(9):
            game._console_key(pygame.K_PAGEUP)
        game.draw()


class TestSearching(Tab):
    def test_names_match_anywhere_without_accents(self):
        player = self.game.player
        self.assertEqual(resolve_item("gyogyito ital", player) or "", resolve_item("gyógyító ital", player) or "")
        console = DevConsole(buffer="add kard")
        found = console.suggestions(player)
        self.assertGreater(len(found), 5)
        self.assertTrue(any(not name.lower().startswith("kard") for name in found))
        self.assertEqual(resolve_item(item_name("greatsword")[2:], player), "greatsword")

    def test_an_unclear_name_lists_what_it_could_be(self):
        before = dict(self.game.player.inventory)
        answer = self.run_line("add itala")
        self.assertIn("Többre is illik", answer)
        self.assertIn("Nincs ilyen", self.run_line("add zzzzz"))
        self.assertEqual(self.game.player.inventory, before)

    def test_tab_steps_forth_and_back_and_keeps_the_count(self):
        player = self.game.player
        console = DevConsole(buffer="add kard 3")
        names = console.suggestions(player)
        console.complete(player)
        self.assertEqual(console.buffer, f"add {names[0]} 3")
        console.complete(player)
        self.assertEqual(console.buffer, f"add {names[1]} 3")
        console.complete(player, -1)
        console.complete(player, -1)
        self.assertEqual(console.buffer, f"add {names[-1]} 3")
        console.complete(player)
        self.assertEqual(console.buffer, f"add {names[0]} 3")
        # What Tab writes can be run as it stands.
        for name in names:
            self.assertIsNotNone(resolve_item(name, player), name)

    def test_remove_offers_only_what_the_hero_has(self):
        player = self.game.player
        console = DevConsole(buffer="remove ")
        offered = console.suggestions(player)
        self.assertEqual(len(offered), len({k for k in player.inventory if player.item_count(k) > 0}
                                           | {k for k in player.weapons if player.item_count(k) > 0}))

    def test_upgraded_gear(self):
        self.run_line("add longsword+3 1")
        self.assertEqual(self.game.player.item_count("longsword+3"), 1)

    def test_every_command_with_names_offers_them(self):
        player = self.game.player
        for line, expected in (("subclass ", "Kensai"), ("spawn skorp", "Óriás skorpió"), ("effect derm", "Dermedés"),
                               ("tp st", "stairs"), ("set le", "level"), ("kill ", "all"), ("goto 2", "20")):
            with self.subTest(line=line):
                self.assertIn(expected, DevConsole(buffer=line).suggestions(player))


class TestTheHero(Tab):
    def test_levels_up_and_down(self):
        player = self.game.player
        base = player.max_hp, player.max_stamina, player.thac0, player.prof_bonus
        self.run_line("set level 30")
        self.assertEqual((player.level, player.xp), (30, LEVEL_XP[29]))
        self.run_line("maxtree")
        player.bonus_points.clear()
        for level in (10, 30, 12, 1):
            self.run_line(f"set level {level}")
            self.assertEqual(player.level, level)
            self.assertLessEqual(player.hp, player.max_hp)
            for tier in (*TIER_LEVELS, SUBCLASS_TIER):
                spent = sum(rank for name, rank in player.talents.items() if TALENTS[name].tier == tier)
                self.assertLessEqual(spent, earned_points(level, tier))
        self.assertEqual((player.max_hp, player.max_stamina, player.thac0, player.prof_bonus), base)
        self.run_line("set level 99")
        self.assertEqual(player.level, 30)

    def test_kensai_points_follow_the_level(self):
        player = self.game.player
        self.run_line("set level 30")
        self.run_line("subclass kensai")
        self.assertEqual(player.proficiency_points, 7)
        player.spend_proficiency_point(next(iter(__import__("game.data.items", fromlist=["x"]).PROFICIENCY_NAMES)))
        self.run_line("set level 5")
        self.assertEqual(player.proficiency_points + sum(player.weapon_proficiency.values()), 2)

    def test_points(self):
        player = self.game.player
        self.run_line("points 3 2")
        self.assertEqual([player.talent_points(tier) for tier in (1, 2, 5)], [0, 3, 0])
        self.run_line("points 1")
        self.assertEqual([player.talent_points(tier) for tier in (1, 2, 3, 4, 5)], [1, 4, 1, 1, 1])
        self.assertIn("Használat", self.run_line("points sok"))
        self.assertIn("Használat", self.run_line("points 1 9"))

    def test_every_path_can_be_switched_and_maxed(self):
        for kind in ("harcos", "varazslo", "zsivany", "koborlo"):
            game = self.start(kind)
            player = game.player
            own = [name for name, path in SUBCLASSES.items() if path.parent == kind]
            for name in (*own, own[0]):
                with self.subTest(path=name):
                    self.assertIn("Alkaszt", self.run_line(f"subclass {SUBCLASSES[name].name}"))
                    self.assertEqual(player.hero_class, name)
                    self.run_line("maxtree")
                    self.assertEqual({talent.key: talent.max_rank for talent in available_talents(name)}, player.talents)
                    self.assertTrue(all(player.talent_points(tier) == 0 for tier in (1, 2, 3, 4, 5)))
                    self.assertEqual(bool(player.statuses.immune), name == "szabadfuto")
                    self.assertEqual(player.proficiency_points > 0, name == "kensai")
                    game.update(1 / 30)
                    game.draw()
            foreign = next(name for name, path in SUBCLASSES.items() if path.parent != kind)
            self.assertIn("Nincs ilyen", self.run_line(f"subclass {foreign}"))
            self.assertEqual(player.hero_class, own[0])

    def test_heal_and_effects(self):
        player = self.game.player
        self.run_line("effect poison 30")
        self.assertTrue(player.statuses.has("poison"))
        self.run_line("effect fagyas 60")
        self.assertLessEqual(player.statuses.get("freeze").remaining, 5.0)
        player.hp, player.hunger = 3, 500.0
        self.run_line("heal")
        self.assertEqual((player.hp, player.hunger), (player.max_hp, 0.0))
        self.assertFalse(player.statuses.has("poison") or player.statuses.has("freeze"))
        self.run_line("effect haste 9")
        self.run_line("effect clear")
        self.assertFalse(player.statuses.effects)

    def test_every_effect_can_be_laid_on(self):
        from game.core.status import EFFECT_FACTORIES
        for name in EFFECT_FACTORIES:
            with self.subTest(effect=name):
                self.run_line(f"effect {name} 3")
                self.assertTrue(self.game.player.statuses.has(name))
                self.run_line("effect clear")

    def test_no_cooldown_works_in_the_game_and_on_the_next_floor(self):
        game = self.game
        self.assertIn("BE", self.run_line("nocooldown"))
        self.assertTrue(game.player.no_ability_cooldown and game.engine.no_ability_cooldown)
        self.run_line("goto 3")
        self.assertTrue(game.engine.no_ability_cooldown)
        self.assertIn("KI", self.run_line("cooldown_on"))
        self.assertFalse(game.player.no_ability_cooldown or game.engine.no_ability_cooldown)
        self.run_line("cooldown_off")
        self.start("harcos")
        self.assertFalse(game.player.no_ability_cooldown)


class TestTheFloor(Tab):
    def test_spawn_and_kill(self):
        game = self.game
        foes = lambda: [e for e in game.level.entities if e.alive and e.team == "enemy"]
        game.level.entities[:] = [game.player]
        self.assertIn("Többre is illik", self.run_line("spawn skorpió 3"))
        self.assertIn("x3", self.run_line("spawn óriás skorpió 3"))
        self.run_line("spawn slime 2")
        self.run_line("spawn dwarf_monk")
        slimes = sum(e.template_key == "slime" for e in foes())
        self.assertEqual(slimes, 2)
        self.assertIn("Megölve: 2", self.run_line("kill slime"))
        self.assertTrue(foes())
        self.run_line("kill all")
        self.assertEqual(foes(), [])
        self.assertTrue(game.engine.fallen)
        self.assertTrue(game.player.alive)

    def test_vision_shows_everything(self):
        game = self.start("harcos", floor=3)
        self.run_line("vision")
        level = game.level
        self.assertTrue(all((x, y) in level.explored for y in range(level.h) for x in range(level.w)
                            if level.tile(x, y) in (1, 4)))
        self.assertTrue(all(trap.revealed for trap in level.traps))
        self.assertFalse(level.secret_doors)
        game.draw()

    def test_teleport_switch_and_places(self):
        game = self.start("harcos", floor=6)
        player, level = game.player, game.level
        for where in ("stairs", "up", "shop"):
            self.run_line(f"tp {where}")
            self.assertEqual(game.floor, 6)
            self.assertTrue(level.can_stand(player.x, player.y, player.radius))
        self.assertIn("nincs", self.run_line("tp boss"))
        far = next((x, y) for y in range(level.h) for x in range(level.w)
                   if (x, y) not in level.explored
                   and level.can_stand((x + .5) * TILE, (y + .5) * TILE, player.radius))
        game.minimap.tile_at = lambda pos: far
        self.assertFalse(game._minimap_travel((0, 0)))
        self.assertIn("BE", self.run_line("tp"))
        self.assertTrue(game._minimap_travel((0, 0)))
        self.assertEqual((int(player.x // TILE), int(player.y // TILE)), far)
        self.assertIn(far, level.visible)
        self.assertIn("KI", self.run_line("tp"))

    def test_seed(self):
        self.assertIn("91", self.run_line("seed"))


class TestSaving(Tab):
    def round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            load_game_file(self.game, save_game(self.game, 1, Path(folder)))
        return self.game.player

    def test_extra_points_and_the_path_survive(self):
        self.run_line("subclass gladi")
        self.run_line("maxtree")
        self.run_line("points 2 1")
        talents, bonus = dict(self.game.player.talents), dict(self.game.player.bonus_points)
        player = self.round_trip()
        self.assertEqual((player.hero_class, player.talents, player.bonus_points), ("gladiator", talents, bonus))
        self.assertEqual(player.talent_points(1), 2)

    def test_an_ordinary_save_has_no_new_line(self):
        from game.core.save_txt import serialize_game
        self.assertNotIn("TALENT_BONUS", serialize_game(self.game))
        self.run_line("points 1")
        self.assertIn("TALENT_BONUS=1:1,2:1,3:1,4:1,5:1", serialize_game(self.game))
        self.game.player.bonus_points.clear()
        self.assertEqual(self.round_trip().bonus_points, {})


if __name__ == "__main__":
    unittest.main()
