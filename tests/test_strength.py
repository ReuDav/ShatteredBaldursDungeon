"""Strength: what gear asks for, how upgrades help and what a weak grip costs."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.data.classes import CLASS_ORDER, HERO_CLASSES
from game.data.items import ARMORS, SHIELDS, WEAPONS, is_thrown_weapon, strength_missing, strength_needed
from game.data.strength import SPECIAL, eased, grip_share
from game.game import Game

ALL = {**WEAPONS, **ARMORS, **SHIELDS}


class TestNumbers(unittest.TestCase):
    def test_everything_follows_the_ladder(self):
        for key, entry in ALL.items():
            ladder = {1: 10, 2: 12, 3: 14, 4: 16, 5: 18}[entry.tier] - is_thrown_weapon(key)
            self.assertEqual(entry.str_req, SPECIAL.get(key, ladder), key)
        body = [ARMORS[key].str_req for key in ("cloth", "leather", "studded", "chain", "scale", "splint", "plate", "full_plate")]
        self.assertEqual(body, sorted(body))

    def test_the_great_weapons_ask_for_twenty(self):
        for key in ("battle_axe", "greatsword", "greataxe", "war_hammer"):
            self.assertEqual([strength_needed(key + plus) for plus in ("", "+1", "+3")], [20, 19, 18], key)

    def test_starting_gear_is_never_too_heavy(self):
        for name in CLASS_ORDER:
            hero, kit = Player(0, 0, name), HERO_CLASSES[name]
            for key in (*kit.weapons, kit.armor, kit.shield, kit.helm):
                if key:
                    self.assertLessEqual(strength_needed(key), hero.strength, (name, key))

    def test_upgrades_ease_it(self):
        self.assertEqual([eased(15, level) for level in range(6)], [15, 14, 14, 13, 13, 13])
        for key in ("longsword", "plate", "greatshield", "great_helm"):
            need = ALL[key].str_req
            self.assertEqual([strength_needed(key), strength_needed(f"{key}+1"), strength_needed(f"{key}+3")],
                             [need, need - 1, need - 2])


class TestWeakGrip(unittest.TestCase):
    def setUp(self):
        self.level = DungeonGenerator(3).generate(1)
        self.hero = Player(*self.level.start, "harcos")
        self.foe = next(e for e in self.level.entities if e.team == "enemy")
        self.foe.x, self.foe.y = self.hero.x + TILE, self.hero.y
        self.level.entities[:] = [self.hero, self.foe]
        self.engine = CombatEngine(self.level, self.hero, CombatLog(), seed=1)

    def hits(self, strength: int, blows: int = 600) -> tuple[int, int]:
        """(blows that landed, critical ones) with a longsword at level 20."""
        self.hero.stats["STR"], self.hero.thac0 = strength, 2
        landed = crits = 0
        for _ in range(blows):
            self.foe.max_hp = self.foe.hp = 10 ** 6
            self.engine.fx.clear()
            self.engine._melee_attack(self.hero, self.foe, self.hero.attack_style())
            landed += self.foe.hp < 10 ** 6
            crits += any(fx["kind"] == "hit" and fx.get("crit") for fx in self.engine.fx)
        return landed, crits

    def test_far_fewer_hits_and_no_critical_one(self):
        self.hero.add_item("longsword")
        self.hero.equip("longsword")
        strong, crits = self.hits(16)
        self.assertGreater(strong, 540)
        self.assertGreater(crits, 10)
        for missing in (1, 2, 4):
            landed, crits = self.hits(16 - missing)
            self.assertLess(landed, 600 * grip_share(missing) + 70, missing)
            self.assertEqual(crits, 0, missing)

    def test_a_heavy_bow_misses(self):
        self.hero.add_item("heavy_crossbow")
        self.hero.equip("heavy_crossbow")
        landed = 0
        for _ in range(200):
            self.foe.max_hp = self.foe.hp = 10 ** 6
            shot = self.engine.make_missile(self.hero, self.hero.attack_style(), "Lövés", ammo_key="item_dart")
            self.engine._hit_with_projectile(shot, self.foe)
            landed += self.foe.hp < 10 ** 6
        self.assertTrue(10 < landed < 80, landed)


class TestInventoryMark(unittest.TestCase):
    def test_red_mark_while_too_weak(self):
        game = Game(seed=4)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=4)
        game.transition = game.popup = None
        hero = game.player
        hero.add_item("greataxe")
        hero.mark_gear_known("greataxe")
        self.assertEqual(strength_missing("greataxe", hero), 10)
        game.show_inventory, marks = True, []
        for strength in (10, 20):
            hero.stats["STR"] = strength
            game.draw()
            rect = next(r for r, _k, key, _n in game.hud.inventory_rows if key == "greataxe")
            tag = game.canvas.subsurface(pygame.Rect(rect.x + 3, rect.bottom - 16, 30, 13))
            marks.append(pygame.transform.average_color(tag)[:3])
        self.assertGreater(marks[0][0], marks[1][0] + 40)


if __name__ == "__main__":
    unittest.main()
