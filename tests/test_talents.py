"""Skill tree: points, saves, the Zsivány's talents and his two paths."""
from __future__ import annotations

import math
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core import talents as R  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.save_txt import load_game_file, save_game  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.data.abilities import ABILITIES  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.classes import CLASS_ORDER  # noqa: E402
from game.data.talents import (SUBCLASS_LEVELS, TALENTS,  # noqa: E402
                               TIER_LEVELS, ZSIVANY_TREE, earned_points)
from game.game import Game  # noqa: E402
from tests.test_scroll_rage_mirror import open_level  # noqa: E402


def rogue(level=30, path=None, seed=7, **ranks):
    floor = open_level()
    hero = Player(*floor.start, "zsivany")
    hero.level = level
    engine = CombatEngine(floor, hero, CombatLog(), seed=seed)
    hero.max_hp = hero.hp = 1000
    if path:
        assert hero.become_subclass(path)
    for key, rank in ranks.items():
        for _ in range(rank):
            assert hero.learn_talent(key), key
    return floor, hero, engine


def foe(floor, hero, tiles=1.2, key="goblin", hp=500, **fields):
    monster = make_monster(key, hero.x + tiles * TILE, hero.y, 1)
    monster.max_hp = monster.hp = hp
    monster.ac = 20                     # practically always hit
    monster.no_ai = monster.immobile = True
    monster.attack_cooldown = 1e9
    for name, value in fields.items():
        setattr(monster, name, value)
    floor.entities.append(monster)
    return monster


def run(engine, seconds, dt=0.05):
    for _ in range(int(round(seconds / dt))):
        engine.update(dt)


def strike(engine, hero, target, power=1.0):
    engine._melee_attack(hero, target, hero.attack_style(), power=power)


class TestPoints(unittest.TestCase):
    def test_every_level_pays_exactly_one_point(self):
        steps = sorted([*SUBCLASS_LEVELS, *(l for ls in TIER_LEVELS.values() for l in ls)])
        self.assertEqual(steps, list(range(2, 31)))
        self.assertEqual([earned_points(30, t) for t in (1, 2, 3, 4, 5)], [5, 5, 6, 6, 7])

    def test_points_stay_in_their_tier_and_ranks_are_capped(self):
        _floor, hero, _engine = rogue(level=6)
        self.assertEqual(hero.learn_talent("knife_fan"), 0)
        self.assertEqual([hero.learn_talent("roll") for _ in range(3)], [1, 2, 0])
        self.assertEqual(hero.talent_points(1), 3)

    def test_a_path_talent_needs_the_path(self):
        _floor, hero, _engine = rogue()
        self.assertFalse(hero.can_learn("vanish"))
        self.assertTrue(hero.become_subclass("bergyilkos"))
        self.assertTrue(hero.can_learn("vanish"))
        self.assertFalse(hero.can_learn("evasive_armor"))
        self.assertFalse(hero.become_subclass("szabadfuto"))

    def test_classes_without_a_tree_yet_offer_nothing_to_spend(self):
        for key in CLASS_ORDER:
            hero = Player(0, 0, key)
            hero.level = 30
            self.assertEqual(bool(hero.usable_talent_points()), key == "zsivany", key)

    def test_active_talents_are_real_abilities(self):
        for talent in TALENTS.values():
            self.assertEqual(talent.active, talent.key in ABILITIES, talent.key)
        _floor, hero, _engine = rogue(roll=2)
        self.assertEqual(hero.abilities["roll"].cooldown, 7.0)


class TestSaves(unittest.TestCase):
    def test_talents_path_and_quick_bar_survive_a_save(self):
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("zsivany", seed=5)
        hero = game.player
        hero.level = 14
        hero.become_subclass("szabadfuto")
        for key in ("roll", "cached_rations", "knife_fan", "evasive_armor"):
            self.assertTrue(hero.learn_talent(key))
        hero.quick_slots[5] = "knife_fan"
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, Path(folder))
            load_game_file(game, path)
        loaded = game.player
        self.assertIsNot(loaded, hero)
        self.assertEqual((loaded.hero_class, loaded.talents, loaded.quick_slots,
                          loaded.ration_stock),
                         ("szabadfuto", hero.talents, hero.quick_slots, 2))
        self.assertIn("knife_fan", loaded.abilities)
        self.assertTrue(loaded.statuses.immune)

    def test_loaded_ranks_never_exceed_the_level(self):
        _floor, hero, _engine = rogue(level=3)
        hero.restore_talents({"roll": 2, "sucker_punch": 2, "decoy": 3, "junk": 9})
        self.assertEqual(sum(hero.talents.values()), 2)
        self.assertNotIn("decoy", hero.talents)


class TestPassives(unittest.TestCase):
    def test_rations_and_gold(self):
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("zsivany", seed=5)
        hero = game.player
        hero.level = 30
        for key in ("cached_rations", "cached_rations", "thiefs_intuition"):
            hero.learn_talent(key)
        self.assertEqual(hero.ration_stock, 3)
        chest = next(c for floor in range(1, 9) for c in self._chests(game, floor)
                     if not getattr(c, "mimic", False)
                     and not getattr(c, "locked", False)
                     and not getattr(c, "diamond_locked", False) and c.gold >= 10)
        chest.generated = True
        food, gold = hero.item_count("ration"), hero.gold
        chest.loot = []
        game._open_chest(chest)
        self.assertEqual(hero.item_count("ration"), food + 1)
        self.assertEqual(hero.gold - gold, chest.gold + chest.gold * 10 // 100)
        self.assertEqual(hero.ration_stock, 2)

    @staticmethod
    def _chests(game, floor):
        game.load_floor(floor, intro=False)
        return list(game.level.chests)

    def test_first_surprise_blow_is_stronger_once(self):
        floor, hero, engine = rogue(sucker_punch=2)
        target = foe(floor, hero)
        self.assertEqual(R.before_melee(engine, hero, target).flat, 2)
        self.assertEqual(R.before_melee(engine, hero, target).flat, 0)
        seen = foe(floor, hero, provoked=True)
        self.assertEqual(R.before_melee(engine, hero, seen).flat, 0)

    def test_shadows_give_shield_points_that_absorb_damage(self):
        _floor, hero, engine = rogue(protective_shadows=2)
        hero.statuses.add(make_effect("invisible", duration=30.0))
        run(engine, 3.05)
        self.assertEqual(int(hero.barrier), 3)
        run(engine, 5)
        self.assertEqual(int(hero.barrier), 5)
        self.assertEqual(engine.apply_damage(hero, 4, "physical", None), 0)
        self.assertEqual(engine.apply_damage(hero, 4, "physical", None), 3)
        self.assertEqual(hero.hp, hero.max_hp - 3)

    def test_meal_doubles_the_cooldown_clock(self):
        _floor, hero, engine = rogue(mystical_meal=1)
        hero.inventory["bread"] = 1
        hero.cooldowns["backstab"] = 7.0
        self.assertTrue(engine.use_item("bread"))
        run(engine, 2)
        self.assertAlmostEqual(hero.cooldowns["backstab"], 3.0, delta=0.11)

    def test_scroll_hides_the_hero(self):
        _floor, hero, engine = rogue(inscribed_stealth=2)
        hero.inventory["magic_mapping"] = 1
        engine.use_item("magic_mapping")
        self.assertAlmostEqual(hero.statuses.get("invisible").remaining, 5.0)
        hero.statuses.clear_all()
        R.scroll_read(engine, hero, "upgrade_scroll")
        self.assertAlmostEqual(hero.statuses.get("invisible").remaining, 10.0)

    def test_silent_steps_shorten_the_detection_range(self):
        for rank, noticed in ((0, True), (2, False)):
            floor, hero, engine = rogue(silent_steps=rank)
            monster = make_monster("goblin", hero.x + 5 * TILE, hero.y, 1)
            monster.aggro_range = 7.0
            floor.entities.append(monster)
            engine._monster_decide(monster, monster.attack, 5.0)
            self.assertEqual(monster.ai_dir is not None, noticed)

    def test_quick_hands_and_keen_eye(self):
        _floor, hero, _engine = rogue()
        before = hero.attack_style()
        for _ in range(3):
            hero.learn_talent("quick_hands")
            hero.learn_talent("keen_eye")
        after = hero.attack_style()
        self.assertAlmostEqual(after.cooldown / before.cooldown, 0.85)
        self.assertAlmostEqual(hero.proficiency_crit_chance(), 0.15)

    def test_poisoner_poisons_about_forty_percent(self):
        hits = 0
        floor, hero, engine = rogue(poisoner=3)
        for _ in range(300):
            target = foe(floor, hero)
            R.after_melee(engine, hero, target, 5, R.Strike())
            hits += target.statuses.has("poison")
            floor.entities.remove(target)
        self.assertTrue(90 <= hits <= 150, hits)

    def test_thousand_blades_echo_every_third_hit(self):
        floor, hero, engine = rogue(thousand_blades=3)
        target = foe(floor, hero)
        lost = []
        for _ in range(6):
            before = target.hp
            R.after_melee(engine, hero, target, 10, R.Strike())
            lost.append(before - target.hp)
        self.assertEqual(lost, [0, 0, 4, 0, 0, 4])

    def test_ghost_form_once_per_cooldown(self):
        _floor, hero, engine = rogue(ghost_form=1)
        hero.statuses.add(make_effect("bleed"))
        engine.apply_damage(hero, 750, "physical", None)
        self.assertAlmostEqual(hero.statuses.get("invisible").remaining, 2.0)
        self.assertFalse(hero.statuses.has("bleed"))
        hero.statuses.clear_all()
        engine.apply_damage(hero, 10, "physical", None)
        self.assertFalse(hero.statuses.has("invisible"))
        self.assertAlmostEqual(hero.talent_timers["ghost_form"], 90.0)


class TestActives(unittest.TestCase):
    def test_roll_moves_dodges_and_costs_stamina(self):
        _floor, hero, engine = rogue(roll=2)
        x, stamina = hero.x, hero.stamina
        self.assertTrue(engine.begin_ability("roll", aim=(hero.x + 200, hero.y)))
        run(engine, 0.15)
        self.assertEqual(engine.apply_damage(hero, 50, "physical", None), 0)
        run(engine, 0.6)
        self.assertAlmostEqual((hero.x - x) / TILE, 3.0, delta=0.35)
        self.assertEqual(hero.stamina, stamina - 15)
        self.assertGreater(engine.apply_damage(hero, 5, "physical", None), 0)
        hero.stamina, hero.cooldowns = 5.0, {}
        self.assertFalse(engine.begin_ability("roll", aim=(hero.x + 200, hero.y)))

    def test_knife_fan_hits_separate_targets_all_around(self):
        floor, hero, engine = rogue(knife_fan=2)
        ring = [foe(floor, hero, side * 3) for side in (1, -1)]
        ring.append(foe(floor, hero, 0))
        ring[2].y += 3 * TILE
        self.assertTrue(engine.begin_ability("knife_fan", aim=(hero.x + 60, hero.y)))
        run(engine, 1)
        self.assertTrue(all(target.hp < target.max_hp for target in ring))
        self.assertEqual(hero.item_count("throwing_knife"), 0)

    def test_decoys_fade_after_their_time(self):
        floor, hero, engine = rogue(decoy=3)
        self.assertTrue(engine.begin_ability("decoy"))
        run(engine, 1)
        self.assertEqual(engine.mirror_image_count(), 2)
        run(engine, 15)
        self.assertEqual(engine.mirror_image_count(), 0)

    def test_death_mark_raises_damage_and_halves_the_wait_on_death(self):
        floor, hero, engine = rogue(death_mark=3)
        target = foe(floor, hero, 3)
        self.assertTrue(engine.begin_ability("death_mark", target=target))
        run(engine, 0.3)
        self.assertEqual(engine.apply_damage(target, 100, "physical", hero), 145)
        wait = hero.cooldowns["death_mark"]
        engine.apply_damage(target, 9999, "physical", hero)
        self.assertAlmostEqual(hero.cooldowns["death_mark"], wait / 2)


class TestBergyilkos(unittest.TestCase):
    def test_cloak_replaces_the_smoke_bomb_and_ends_with_an_attack(self):
        floor, hero, engine = rogue(path="bergyilkos")
        self.assertNotIn("smoke_bomb", hero.abilities)
        self.assertIn("shadow_cloak", hero.quick_slots)
        target = foe(floor, hero)
        engine.begin_ability("shadow_cloak")
        run(engine, 0.2)
        self.assertTrue(hero.statuses.has("invisible"))
        run(engine, 2)
        self.assertAlmostEqual(hero.cooldowns["shadow_cloak"], 30.0, delta=0.1)
        strike(engine, hero, target)
        self.assertFalse(hero.statuses.has("invisible"))
        run(engine, 1)
        self.assertAlmostEqual(hero.cooldowns["shadow_cloak"], 29.0, delta=0.15)

    def test_preparation_levels(self):
        _floor, hero, engine = rogue(path="bergyilkos")
        hero.statuses.add(make_effect("invisible", duration=30.0))
        found = []
        for wait in (0.5, 0.6, 2.0, 2.0, 4.0):
            run(engine, wait)
            found.append(R.prep_level(hero))
        self.assertEqual(found, [0, 1, 2, 3, 4])

    def _prepared(self, seconds, **ranks):
        floor, hero, engine = rogue(path="bergyilkos", **ranks)
        hero.statuses.add(make_effect("invisible", duration=30.0))
        hero.prep_time = seconds
        return floor, hero, engine

    def test_execution_threshold_and_boss_share(self):
        for hp, boss, dead in ((490, False, True), (560, False, False),
                               (95, True, True), (130, True, False)):
            floor, hero, engine = self._prepared(9.5)
            target = foe(floor, hero, hp=1000)
            target.hp = hp
            target.is_boss = boss
            R._try_execute(engine, hero, target, 4)
            self.assertEqual(not target.alive, dead, (hp, boss))

    def test_top_talent_kills_any_ordinary_enemy(self):
        floor, hero, engine = self._prepared(9.5, enhanced_lethality=3)
        target = foe(floor, hero, hp=5000)
        strike(engine, hero, target)
        self.assertFalse(target.alive)

    def test_blink_reaches_a_distant_target(self):
        floor, hero, engine = self._prepared(9.5, assassins_reach=3)
        target = foe(floor, hero, 8)
        self.assertTrue(engine.player_attack(target))
        self.assertLess(hero.distance_tiles(target), 1.6)
        run(engine, 0.5)
        self.assertLess(target.hp, target.max_hp)
        plain_floor, plain, plain_engine = rogue()
        self.assertFalse(plain_engine.player_attack(foe(plain_floor, plain, 8)))

    def test_vanish_returns_the_cloak_sooner(self):
        floor, hero, engine = self._prepared(9.5, enhanced_lethality=3, vanish=3)
        hero.cooldowns["shadow_cloak"] = 30.0
        strike(engine, hero, foe(floor, hero))
        self.assertAlmostEqual(hero.cooldowns["shadow_cloak"], 9.0)

    def test_other_heroes_keep_their_invisibility_when_attacking(self):
        floor, hero, engine = rogue()
        hero.statuses.add(make_effect("invisible"))
        strike(engine, hero, foe(floor, hero))
        self.assertTrue(hero.statuses.has("invisible"))


class TestSzabadfuto(unittest.TestCase):
    def test_nothing_slows_or_roots_him(self):
        floor, hero, engine = rogue(path="szabadfuto")
        for key in ("slow", "root", "cripple"):
            hero.statuses.add(make_effect(key))
            for _ in range(20):
                self.assertFalse(engine.try_status(hero, key, dc=99))
                self.assertFalse(engine._apply_weapon_status(hero, key, 99))
            self.assertFalse(hero.statuses.has(key))
        hero.statuses.add(make_effect("confusion"))
        self.assertEqual(hero.speed_multiplier, 1.0)
        floor.is_water = lambda x, y: True
        x = hero.x
        hero.move(floor, 1, 0, 0.1)
        self.assertAlmostEqual(hero.x - x, hero.speed * TILE * 0.1, places=3)

    def test_ordinary_rogue_is_still_slowed(self):
        _floor, hero, _engine = rogue()
        hero.statuses.add(make_effect("root"))
        self.assertEqual(hero.speed_multiplier, 0.0)

    def test_momentum_builds_fades_and_pays_for_freerunning(self):
        _floor, hero, engine = rogue(path="szabadfuto")
        self.assertFalse(engine.begin_ability("freerun"))
        hero.moving = True
        run(engine, 12)
        self.assertAlmostEqual(hero.momentum, 10.0)
        hero.moving = False
        run(engine, 1.05)
        self.assertEqual(hero.momentum, 7.0)
        hero.momentum = 10.0
        self.assertTrue(engine.begin_ability("freerun"))
        run(engine, 0.1)
        self.assertEqual(hero.speed_multiplier, 2.0)
        self.assertAlmostEqual(R.dodge_chance(hero), 0.15)
        run(engine, 20.1)
        self.assertEqual(hero.speed_multiplier, 1.0)
        self.assertAlmostEqual(hero.cooldowns["freerun"], 50.0, delta=0.4)
        hero.moving = True
        run(engine, 5)
        self.assertEqual(hero.momentum, 0.0, "no momentum during the cooldown")

    def test_dodge_counts_spare_strength_and_is_capped(self):
        _floor, hero, engine = rogue(path="szabadfuto", evasive_armor=3)
        hero.freerun_left = 5.0
        hero.armor_key, hero.stats["STR"] = "chain", 16
        self.assertAlmostEqual(R.dodge_chance(hero), 0.27)
        hero.stats["STR"] = 60
        self.assertAlmostEqual(R.dodge_chance(hero), 0.60)
        avoided = sum(R.dodges(engine, hero) for _ in range(500))
        self.assertTrue(250 <= avoided <= 350, avoided)

    def test_stealth_talent_feeds_and_keeps_the_run(self):
        _floor, hero, engine = rogue(path="szabadfuto", speedy_stealth=3)
        hero.statuses.add(make_effect("invisible", duration=60.0))
        run(engine, 5.05)
        self.assertAlmostEqual(hero.momentum, 10.0)
        self.assertEqual(hero.speed_multiplier, 2.0)
        hero.freerun_left, hero.freerun_spent = 4.0, 2
        run(engine, 3)
        self.assertEqual(hero.freerun_left, 4.0)

    def test_freerunning_throws_hit_harder(self):
        _floor, hero, engine = rogue(path="szabadfuto", projectile_momentum=3)
        hero.freerun_left = 10.0
        hero.inventory["kunai"] = 1
        self.assertTrue(engine.throw_weapon("kunai", (hero.x + 90, hero.y)))
        self.assertAlmostEqual(engine.projectiles[-1].power, 1.45)
        self.assertEqual(engine.projectiles[-1].radius, 15)

    def test_blade_rush_cuts_everyone_on_the_way(self):
        floor, hero, engine = rogue(path="szabadfuto", blade_rush=3)
        line = [foe(floor, hero, tiles) for tiles in (1.5, 3.0)]
        aside = foe(floor, hero, 2)
        aside.y += 3 * TILE
        x = hero.x
        self.assertTrue(engine.begin_ability("blade_rush", aim=(hero.x + 300, hero.y)))
        run(engine, 0.3)
        self.assertGreater(hero.x - x, 4 * TILE)
        self.assertTrue(all(target.hp < target.max_hp for target in line))
        self.assertEqual(aside.hp, aside.max_hp)


class TestWindow(unittest.TestCase):
    def test_every_talent_and_path_ability_has_its_own_icon(self):
        import pygame
        from game.ui.talent_icons import talent_icon
        pictures = set()
        for key in (*TALENTS, "shadow_cloak", "freerun"):
            icon = talent_icon(key, 40)
            self.assertIsNotNone(icon, key)
            pictures.add(pygame.image.tobytes(icon, "RGBA"))
            grey = talent_icon(key, 40, lit=False)
            red, green, blue, _alpha = pygame.transform.average_color(grey)
            self.assertLessEqual(max(red, green, blue) - min(red, green, blue), 1, key)
        self.assertEqual(len(pictures), len(TALENTS) + 2)
        self.assertIsNone(talent_icon("no_such_talent", 40))

    def test_tooltips_fit_the_window_for_every_talent(self):
        import pygame
        from game.config import LOGICAL_H, LOGICAL_W
        from game.ui.talent_panel import _draw_tooltip
        surface = pygame.Surface((LOGICAL_W, LOGICAL_H))
        _floor, hero, _engine = rogue(level=16, path="bergyilkos", roll=2, decoy=1)
        for key in TALENTS:
            for pos in ((0, 0), (LOGICAL_W, LOGICAL_H)):
                surface.fill((1, 2, 3))
                _draw_tooltip(surface, hero, key, pos)
                for x in (2, LOGICAL_W - 3):
                    for y in range(0, LOGICAL_H, 20):
                        self.assertEqual(surface.get_at((x, y))[:3], (1, 2, 3), key)

    def test_learning_by_mouse_and_choosing_a_path(self):
        import pygame
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("zsivany", seed=5)
        hero = game.player
        hero.level = 12
        game.draw()
        game._on_click(game.hud.talent_badge_rect.center, 1)
        self.assertTrue(game.talent_menu and game.paused)
        game.draw()
        self.assertEqual(len(game.hud.talent_rects), len(ZSIVANY_TREE))
        under_map = next(r for r, key in game.hud.talent_rects if key == "knife_fan")
        self.assertTrue(game.minimap.rect.collidepoint(under_map.center))
        self.assertFalse(game._minimap_mouse_down(under_map.center, 1))
        rect = next(r for r, key in game.hud.talent_rects if key == "roll")
        game._on_click(rect.center, 1)
        self.assertEqual(hero.talent("roll"), 0, "the first click only selects")
        game.draw()
        game._on_click(game.hud.talent_learn_rect.center, 1)
        self.assertEqual(hero.talent("roll"), 1)
        # Right click: details only; again or Esc closes them, not the window.
        for close in (lambda: game._on_click(rect.center, 3),
                      lambda: game._on_key(pygame.K_ESCAPE)):
            game._on_click(rect.center, 3)
            self.assertEqual(game.talent_tip[0], "roll")
            game.draw()
            close()
            self.assertIsNone(game.talent_tip)
            self.assertTrue(game.talent_menu)
        self.assertEqual(hero.talent("roll"), 1, "a right click never learns")
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.talent_menu or game.paused)
        hero.add_item("tengu_mask")
        game._use_item("tengu_mask")
        game._popup_choice("szabadfuto")
        self.assertEqual(hero.hero_class, "szabadfuto")
        self.assertEqual(hero.item_count("tengu_mask"), 0)
        game.draw()

    def test_mask_is_kept_by_classes_whose_paths_are_not_ready(self):
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("koborlo", seed=5)
        game.player.add_item("tengu_mask")
        game._use_item("tengu_mask")
        self.assertIsNone(game.popup)
        self.assertEqual(game.player.item_count("tengu_mask"), 1)


if __name__ == "__main__":
    unittest.main()
