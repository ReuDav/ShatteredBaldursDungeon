"""Skill trees and mask paths of the Harcos, the Varázsló and the Kóborló."""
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
from game.core import class_talents as K  # noqa: E402
from game.core import talents as R  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.gladiator import perform_combo  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.save_txt import load_game_file, save_game  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.data.abilities import ABILITIES, CLASS_ABILITIES  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.classes import CLASS_ORDER, SUBCLASSES, subclass_choices  # noqa: E402
from game.data.talents import (CLASS_TREES, SUBCLASS_TIER, SUBCLASS_TREES,  # noqa: E402
                               TALENTS, ability_at_rank)
from game.game import Game  # noqa: E402
from game.core.world import FLOOR, WALL, Level  # noqa: E402
from game.data.zones import zone_for  # noqa: E402


def open_level() -> Level:
    """One great empty hall; the stairs are far from the hero's place."""
    tiles = [[FLOOR if 1 < x < 46 and 1 < y < 30 else WALL for x in range(48)]
             for y in range(32)]
    return Level(1, zone_for(1), tiles, [], (4.5 * TILE, 4.5 * TILE),
                 (43.5 * TILE, 4.5 * TILE), 1)


def hero_of(cls, path=None, level=30, seed=7, hp=1000, **ranks):
    floor = open_level()
    hero = Player(20.5 * TILE, 16.5 * TILE, cls)
    hero.level = level
    engine = CombatEngine(floor, hero, CombatLog(), seed=seed)
    hero.max_hp = hero.hp = hp
    if path:
        assert hero.become_subclass(path)
    for key, rank in ranks.items():
        for _ in range(rank):
            assert hero.learn_talent(key), key
    return floor, hero, engine


def foe(floor, hero, tiles=1.2, side=0.0, key="goblin", hp=5000, **fields):
    monster = make_monster(key, hero.x + tiles * TILE, hero.y + side * TILE, 1)
    monster.max_hp = monster.hp = hp
    monster.ac = 30                     # always hit
    monster.flat_dr, monster.resist_pct = 0, 0.0
    monster.no_ai = monster.immobile = True
    monster.speed = 0.0
    monster.attack_cooldown = 1e9
    for name, value in fields.items():
        setattr(monster, name, value)
    floor.entities.append(monster)
    return monster


def run(engine, seconds, dt=0.05):
    for _ in range(int(round(seconds / dt))):
        engine.update(dt)


def strike(engine, hero, target, **more):
    engine._melee_attack(hero, target, hero.attack_style(), **more)


def blow(engine, hero, target, **more):
    """Damage of one plain melee hit with fixed dice."""
    before = target.hp
    strike(engine, hero, target, **more)
    return before - target.hp


def steady(engine):
    """Every die shows the same face, no natural 1 or 20."""
    engine.roller.die = lambda sides: (sides + 1) // 2
    engine.rng.random = lambda: 0.99


def use(engine, hero, key, target=None, aim=None, wait=0.0):
    hero.facing = (1.0, 0.0)
    ok = engine.begin_ability(key, aim=aim, target=target)
    run(engine, hero.abilities[key].windup + 0.06 + wait)
    return ok


class TestTheTrees(unittest.TestCase):
    def test_every_class_and_path_is_complete(self):
        for key in CLASS_ORDER:
            tree = CLASS_TREES[key]
            self.assertEqual([sum(t.tier == n for t in tree) for n in (1, 2, 3, 4)],
                             [4, 5, 4, 3], key)
            self.assertEqual(len(subclass_choices(key)), 2)
        for key in SUBCLASSES:
            self.assertEqual([t.tier for t in SUBCLASS_TREES[key]], [SUBCLASS_TIER] * 4)
        names = [t.key for tree in (*CLASS_TREES.values(), *SUBCLASS_TREES.values())
                 for t in tree]
        self.assertEqual(len(names), len(set(names)))

    def test_every_active_talent_has_a_rule_for_each_rank(self):
        for talent in TALENTS.values():
            self.assertEqual(talent.active, talent.key in ABILITIES, talent.key)
            if talent.active:
                self.assertIn(ABILITIES[talent.key].kind, R.ABILITY_KINDS)
                for rank in range(1, talent.max_rank + 1):
                    self.assertIn(f"+{rank}", ability_at_rank(talent.key, rank).description)

    def test_every_picture_exists(self):
        from game.render3d.ability_fx import _DRAW
        from game.render3d.hero_anim import MOVES
        from game.ui.talent_icons import ICONS
        for key in {*TALENTS, "raise_skeleton", "overgrowth"}:
            self.assertIn(key, ICONS)
        for keys in CLASS_ABILITIES.values():
            for key in keys:
                self.assertIn(key, MOVES)
        for talent in TALENTS.values():
            if talent.active:
                self.assertIn(talent.key, MOVES)
        for kind in ("leap", "wind", "sparks", "vortex", "meteor", "bones", "arrows",
                     "thorns"):
            self.assertIn(kind, _DRAW)

    def test_all_points_can_be_spent_on_every_path(self):
        for path, entry in SUBCLASSES.items():
            hero = Player(0, 0, entry.parent)
            hero.level = 30
            hero.become_subclass(path)
            for _ in range(29):
                key = next(k for k in (*(t.key for t in CLASS_TREES[entry.parent]),
                                       *(t.key for t in SUBCLASS_TREES[path]))
                           if hero.can_learn(k))
                hero.learn_talent(key)
            self.assertEqual(hero.usable_talent_points(), 0, path)
            self.assertEqual(sum(hero.talents.values()), 29)

    def test_choosing_a_path_keeps_learned_abilities_and_the_bar(self):
        for path, new in (("kensai", "kai"), ("nekromanta", "raise_skeleton"),
                          ("vador", "overgrowth")):
            parent = SUBCLASSES[path].parent
            learned = {"harcos": "charge", "varazslo": "blink", "koborlo": "triple_shot"}[parent]
            tree = TALENTS[learned].tier
            _floor, hero, _engine = hero_of(parent, **{learned: 1})
            hero.quick_slots[3] = learned
            self.assertTrue(hero.become_subclass(path))
            self.assertIn(learned, hero.abilities, tree)
            self.assertEqual(hero.quick_slots[3], learned)
            self.assertIn(new, hero.abilities)
            self.assertIn(new, hero.quick_slots)

    def test_a_save_brings_back_path_talents_and_hidden_fruit(self):
        for path, learned in (("nekromanta", ("blink", "bone_army")),
                              ("gladiator", ("charge", "arena_king")),
                              ("vador", ("natures_bounty", "barkskin"))):
            game = Game(seed=5)
            self.addCleanup(game.audio.shutdown)
            parent = SUBCLASSES[path].parent
            game.start_new_game(parent, seed=5)
            game.player.level = 14
            game.player.become_subclass(path)
            for key in learned:
                self.assertTrue(game.player.learn_talent(key))
            old = game.player
            with tempfile.TemporaryDirectory() as folder:
                load_game_file(game, save_game(game, 1, Path(folder)))
            self.assertEqual((game.player.hero_class, game.player.talents,
                              game.player.ration_stock, list(game.player.abilities)),
                             (path, old.talents, old.ration_stock, list(old.abilities)))


class TestHarcos(unittest.TestCase):
    def test_hearty_meal_only_when_badly_hurt(self):
        _floor, hero, engine = hero_of("harcos", hearty_meal=2)
        hero.hp = 330
        R.meal_eaten(engine, hero)
        self.assertEqual(hero.hp, 336)
        hero.hp = 340
        R.meal_eaten(engine, hero)
        self.assertEqual(hero.hp, 340)

    def test_veterans_intuition_speeds_up_identification(self):
        _floor, hero, _engine = hero_of("harcos", veterans_intuition=1)
        hero.weapon_key = "sword+1"
        hero.gear_id_thresholds["sword+1"] = 210
        hero.tick_gear_identification(119)
        self.assertFalse(hero.gear_fully_identified("sword+1"))
        hero.tick_gear_identification(2)
        self.assertTrue(hero.gear_fully_identified("sword+1"))
        hero.learn_talent("veterans_intuition")
        hero.add_item("plate+1")
        self.assertTrue(hero.gear_fully_identified("plate+1"))

    def test_provoked_anger_after_a_block_and_a_broken_barrier(self):
        floor, hero, engine = hero_of("harcos", provoked_anger=2)
        steady(engine)
        target = foe(floor, hero)
        plain = blow(engine, hero, target)
        K.shield_blocked(engine, hero)
        self.assertEqual(blow(engine, hero, target), plain + 5)
        self.assertEqual(blow(engine, hero, target), plain)     # spent
        hero.grant_barrier(4)
        engine.apply_damage(hero, 10, "physical", target)
        self.assertGreater(hero.t.anger, 0.0)
        run(engine, 6.2)
        self.assertEqual(blow(engine, hero, target), plain)     # forgotten

    def test_charge_runs_strikes_and_stuns(self):
        floor, hero, engine = hero_of("harcos", charge=2)
        target = foe(floor, hero, 4.5)
        self.assertTrue(use(engine, hero, "charge", target))
        self.assertLess(hero.distance_tiles(target), 1.4)
        self.assertLess(target.hp, target.max_hp)
        self.assertTrue(target.statuses.has("stun"))
        hero.cooldowns.clear()
        self.assertFalse(engine.begin_ability("charge", aim=(hero.x - 90, hero.y)))
        self.assertNotIn("charge", hero.cooldowns)      # a refusal costs nothing

    def test_iron_stomach_for_two_seconds(self):
        floor, hero, engine = hero_of("harcos", iron_stomach=1)
        R.meal_eaten(engine, hero)
        self.assertEqual(engine.apply_damage(hero, 20, "physical", None), 5)
        hero.learn_talent("iron_stomach")
        self.assertEqual(engine.apply_damage(hero, 20, "physical", None), 0)
        run(engine, 2.1)
        self.assertEqual(engine.apply_damage(hero, 20, "physical", None), 20)

    def test_liquid_willpower_doubles_for_strength(self):
        _floor, hero, engine = hero_of("harcos", hp=120, liquid_willpower=2)
        hero.inventory.update(heal_potion=1, strength_potion=1)
        engine.use_item("heal_potion")
        self.assertEqual(hero.barrier, 12)
        hero.use_cooldown = hero.barrier = 0
        engine.use_item("strength_potion")
        self.assertEqual(hero.barrier, 24)

    def test_lethal_momentum_readies_the_weapon(self):
        floor, hero, engine = hero_of("harcos", lethal_momentum=2)
        hero.attack_cooldown = 5.0
        strike(engine, hero, foe(floor, hero, hp=1))
        self.assertEqual(hero.attack_cooldown, 0.0)

    def test_improvised_throw_blinds_and_leaves_the_thing_there(self):
        floor, hero, engine = hero_of("harcos", improvised_throw=2)
        hero.inventory = {**{hero.weapon_key: 1, hero.armor_key: 1}, "bread": 2, "ankh": 1}
        target = foe(floor, hero, 4.0)
        self.assertTrue(use(engine, hero, "improvised_throw", target, wait=0.6))
        self.assertTrue(target.statuses.has("blind"))
        self.assertEqual(target.hp, target.max_hp)
        self.assertEqual(hero.item_count("bread"), 1)
        self.assertEqual([item.key for item in floor.items], ["bread"])

    def test_ground_slam_reaches_only_its_circle(self):
        floor, hero, engine = hero_of("harcos", ground_slam=2)
        near = [foe(floor, hero, 1.5), foe(floor, hero, -1.5)]
        far = foe(floor, hero, 4.0)
        use(engine, hero, "ground_slam")
        for enemy in near:
            self.assertLess(enemy.hp, enemy.max_hp)
            self.assertTrue(enemy.statuses.has("slow"))
        self.assertEqual(far.hp, far.max_hp)

    def test_hold_fast_needs_a_second_of_rest(self):
        _floor, hero, engine = hero_of("harcos", "gladiator", hold_fast=3)
        base = hero.ac_eff
        hero.register_combo_hit()
        run(engine, 1.1)
        self.assertEqual(hero.ac_eff, base - 3)
        left = hero.combo_timer
        run(engine, 2.0)
        self.assertEqual(hero.combo_timer, left)
        hero.moving = True
        engine.update(0.05)
        self.assertEqual(hero.ac_eff, base)

    def test_strongman_rounds_down_and_leaves_the_stat_alone(self):
        _floor, hero, _engine = hero_of("harcos", strongman=3)
        hero.stats["STR"] = 14
        self.assertEqual((hero.strength, hero.stats["STR"]), (16, 14))

    def test_warlord_improves_the_battle_cry(self):
        _floor, hero, engine = hero_of("harcos", warlord=3)
        use(engine, hero, "battle_cry")
        cry = hero.statuses.get("battle_cry")
        self.assertEqual((cry.potency, cry.duration), (4, 18.0))

    def test_shield_wall_guards_the_front_only(self):
        floor, hero, engine = hero_of("harcos", shield_wall=3)
        front, back = foe(floor, hero, 1.2), foe(floor, hero, -1.2)
        use(engine, hero, "shield_wall")
        self.assertEqual(engine.apply_damage(hero, 100, "physical", front), 65)
        self.assertEqual(engine.apply_damage(hero, 100, "physical", back), 100)
        self.assertAlmostEqual(hero.speed_multiplier, 0.6)
        hero.weapon_key, hero.shield_key = "sword", "small_shield"
        hero.cooldowns.clear()
        if hero.active_shield_key:
            use(engine, hero, "shield_wall")
            self.assertEqual(engine.apply_damage(hero, 100, "physical", front), 30)

    def test_last_bastion_once_per_wait(self):
        _floor, hero, engine = hero_of("harcos", hp=280, last_bastion=3)
        engine.apply_damage(hero, 9999, "physical", None)
        self.assertEqual((hero.hp, hero.alive), (1, True))
        engine.update(0.01)
        self.assertEqual(int(hero.barrier), 98)
        engine.apply_damage(hero, 9999, "physical", None)
        self.assertFalse(hero.alive)

    def test_armor_break_stacks_up_to_its_limit(self):
        floor, hero, engine = hero_of("harcos", armor_break=3)
        target = foe(floor, hero)
        seen = []
        for _ in range(6):
            strike(engine, hero, target)
            seen.append(target.statuses.get("armor_break").ac_mod)
        self.assertEqual(seen, [1, 2, 3, 4, 4, 4])

    def test_heroic_leap_flies_over_enemies(self):
        floor, hero, engine = hero_of("harcos", heroic_leap=3)
        x = hero.x
        between, there = foe(floor, hero, 2.0), foe(floor, hero, 7.0)
        use(engine, hero, "heroic_leap", aim=(x + 6 * TILE, hero.y))
        self.assertAlmostEqual((hero.x - x) / TILE, 6.0, delta=0.5)
        self.assertEqual(between.hp, between.max_hp)
        self.assertLess(there.hp, there.max_hp)
        self.assertTrue(there.statuses.has("stun"))


class TestGladiatorAndKensai(unittest.TestCase):
    def test_bleeding_momentum_and_arena_king(self):
        floor, hero, engine = hero_of("harcos", "gladiator", bleeding_momentum=3,
                                      arena_king=1)
        strike(engine, hero, foe(floor, hero))
        self.assertEqual((hero.combo_stacks, hero.combo_timer), (1, 7.5))
        use(engine, hero, "arena_king")
        strike(engine, hero, foe(floor, hero, hp=1))
        self.assertEqual((hero.combo_stacks, hero.combo_timer), (3, 30.0))

    def test_lethal_defense_rewards_a_deadly_combo(self):
        floor, hero, engine = hero_of("harcos", "gladiator", hp=280, lethal_defense=3)
        hero.combo_stacks, hero.cooldowns["shield_bash"] = 21, 12.0
        foe(floor, hero, hp=1)
        self.assertTrue(perform_combo(engine, 1))
        self.assertTrue(hero.ability_ready("shield_bash"))
        self.assertEqual(int(hero.barrier), 42)

    def test_enhanced_combos(self):
        floor, hero, engine = hero_of("harcos", "gladiator", enhanced_combo=3)
        target = foe(floor, hero, immobile=False)
        hero.combo_stacks = 21
        x = target.x
        perform_combo(engine, 1)
        self.assertAlmostEqual((target.x - x) / TILE, 3.0, delta=0.2)
        hero.combo_stacks = 21
        hero.x = target.x - 6 * TILE
        self.assertTrue(perform_combo(engine, 6))       # leaps seven tiles at most
        self.assertLess(hero.distance_tiles(target), 1.6)
        hero.combo_stacks = 21
        perform_combo(engine, 3)
        self.assertEqual(hero.statuses.get("shield").ac_mod, -5)

    def test_glowing_blade_changes_kai(self):
        _floor, hero, _engine = hero_of("harcos", "kensai", glowing_blade=3)
        kai = hero.abilities["kai"]
        self.assertEqual((kai.status_duration, kai.cooldown), (16.0, 54.0))

    def test_sword_wind_cuts_a_line_and_obeys_kai(self):
        floor, hero, engine = hero_of("harcos", "kensai", sword_wind=3)
        steady(engine)
        line = [foe(floor, hero, 2.0), foe(floor, hero, 5.0)]
        beside = foe(floor, hero, 3.0, side=2.0)
        hero.statuses.add(make_effect("kai"))
        use(engine, hero, "sword_wind", aim=(hero.x + 200, hero.y))
        dice = hero.attack_style().dice
        most = dice.count * dice.sides + dice.bonus + hero.damage_bonus()
        self.assertEqual([enemy.max_hp - enemy.hp for enemy in line], [int(most * 1.4)] * 2)
        self.assertEqual(beside.hp, beside.max_hp)

    def test_flowing_stance_without_a_shield(self):
        _floor, hero, _engine = hero_of("harcos", "kensai", flowing_stance=3)
        hero.shield_key = None
        self.assertEqual(hero.ac_eff, -3)
        self.assertAlmostEqual(R.dodge_chance(hero), 0.15)
        hero.weapon_key = "bow"
        self.assertEqual((hero.ac_eff, R.dodge_chance(hero)), (0, 0.0))

    def test_first_strike_once_per_enemy(self):
        floor, hero, engine = hero_of("harcos", "kensai", first_strike=2)
        steady(engine)
        target = foe(floor, hero)
        first, second = blow(engine, hero, target), blow(engine, hero, target)
        self.assertEqual(first, round(second * 1.5))


class TestVarazslo(unittest.TestCase):
    def missile(self, engine, hero, target):
        before = target.hp
        hero.cooldowns.clear()
        self.assertTrue(use(engine, hero, "arcane_missile", target, wait=0.6))
        return before - target.hp

    def test_empowering_meal_lasts_three_spells(self):
        floor, hero, engine = hero_of("varazslo", empowering_meal=2)
        steady(engine)
        target = foe(floor, hero, 3.0)
        plain = self.missile(engine, hero, target)
        R.meal_eaten(engine, hero)
        self.assertEqual([self.missile(engine, hero, target) - plain for _ in range(4)],
                         [3, 3, 3, 0])

    def test_scholars_intuition_knows_some_scrolls(self):
        known = 0
        for _ in range(200):
            _floor, hero, _engine = None, Player(0, 0, "varazslo"), None
            hero.level = 30
            hero.talents["scholars_intuition"] = 2
            hero.add_item("rage" if "rage" in hero.identified_scrolls else "teleportation")
            known += "teleportation" in hero.identified_scrolls
        self.assertTrue(105 < known < 158, known)

    def test_lingering_magic_strengthens_one_blow(self):
        floor, hero, engine = hero_of("varazslo", lingering_magic=2)
        hero.weapon_key = "dagger"
        steady(engine)
        target = foe(floor, hero)
        plain = blow(engine, hero, target)
        self.missile(engine, hero, target)
        self.assertEqual([blow(engine, hero, target) - plain for _ in range(2)], [2, 0])

    def test_spark_spray_is_a_cone(self):
        floor, hero, engine = hero_of("varazslo", spark_spray=2)
        steady(engine)
        inside, beside = foe(floor, hero, 3.0, 0.8), foe(floor, hero, 1.5, 2.5)
        behind, far = foe(floor, hero, -2.0), foe(floor, hero, 6.0)
        use(engine, hero, "spark_spray", aim=(hero.x + 200, hero.y))
        self.assertEqual(inside.max_hp - inside.hp, 3 + 3 + hero.stat_mod("INT"))
        for enemy in (beside, behind, far):
            self.assertEqual(enemy.hp, enemy.max_hp)

    def test_backup_barrier_when_everything_waits(self):
        _floor, hero, engine = hero_of("varazslo", level=20, backup_barrier=2)
        for key in ("arcane_missile", "frost_nova"):
            hero.cooldowns[key] = 9.0
        engine.update(0.05)
        self.assertEqual(hero.barrier, 0)
        hero.cooldowns["chain_lightning"] = 9.0
        engine.update(0.05)
        self.assertEqual(int(hero.barrier), 15)
        hero.barrier = 0
        run(engine, 1.0)
        self.assertEqual(hero.barrier, 0)

    def test_energizing_meal(self):
        _floor, hero, engine = hero_of("varazslo", energizing_meal=2)
        hero.cooldowns["frost_nova"] = 20.0
        R.meal_eaten(engine, hero)
        run(engine, 8.0)
        self.assertAlmostEqual(hero.cooldowns["frost_nova"], 4.0, delta=0.15)

    def test_spell_bonuses_add_up(self):
        floor, hero, engine = hero_of("varazslo", "warlock", inscribed_power=2,
                                      desperate_power=3, blood_pact=3)
        steady(engine)
        target = foe(floor, hero, 3.0)
        plain = self.missile(engine, hero, target)
        R.scroll_read(engine, hero, "upgrade_scroll")
        self.assertEqual(hero.t.inscribed, 6)
        hero.hp = 200
        use(engine, hero, "blood_pact")
        self.assertEqual(hero.hp, 184)
        self.assertAlmostEqual(self.missile(engine, hero, target),
                               plain * (1 + .25 + .45 + .60), delta=1)

    def test_arcane_vision_feels_the_target_through_walls(self):
        floor, hero, engine = hero_of("varazslo", arcane_vision=1)
        target = foe(floor, hero, 3.0)
        self.missile(engine, hero, target)
        self.assertIn(target, hero.t.sensed)
        run(engine, 10.0)
        self.assertNotIn(target, hero.t.sensed)

    def test_blink_lands_where_it_is_aimed(self):
        _floor, hero, engine = hero_of("varazslo", blink=2)
        x, y = hero.x, hero.y
        engine.update(0.05)
        use(engine, hero, "blink", aim=(x + 3 * TILE, y + 2 * TILE))
        self.assertAlmostEqual(hero.x, x + 3 * TILE)
        self.assertAlmostEqual(hero.y, y + 2 * TILE)
        hero.cooldowns.clear()
        use(engine, hero, "blink", aim=(hero.x - 9 * TILE, hero.y))
        self.assertAlmostEqual(abs(hero.x - x - 3 * TILE) / TILE, 6.0, delta=1.0)

    def test_mana_shield_costs_time(self):
        _floor, hero, engine = hero_of("varazslo", hp=150, mana_shield=3)
        hero.cooldowns["chain_lightning"] = 8.0
        use(engine, hero, "mana_shield")
        self.assertEqual(int(hero.barrier), 36)
        self.assertAlmostEqual(hero.cooldowns["arcane_missile"], 4.0, delta=0.1)
        self.assertGreater(hero.cooldowns["chain_lightning"], 7.0)

    def test_elemental_master_and_arcane_body_change_the_dice(self):
        _floor, hero, engine = hero_of("varazslo", elemental_master=3, arcane_body=3)
        missile = hero.abilities["arcane_missile"]
        self.assertEqual(missile.dice, (5, 6, 2 + 6))
        self.assertEqual(hero.abilities["frost_nova"].dice, (5, 6, 2 + 3))
        self.assertEqual(engine.apply_damage(hero, 100, "physical", None), 85)

    def test_gravity_well_gathers_but_not_a_boss(self):
        floor, hero, engine = hero_of("varazslo", gravity_well=3)
        x, y = hero.x + 5 * TILE, hero.y
        loose = [foe(floor, hero, 5 + dx, dy, immobile=False)
                 for dx, dy in ((2, 1), (-2, 1), (0, -2))]
        boss = foe(floor, hero, 5, 3, immobile=False, is_boss=True)
        spot = boss.x, boss.y
        use(engine, hero, "gravity_well", aim=(x, y))
        for enemy in loose:
            self.assertLess(math.hypot(enemy.x - x, enemy.y - y), 1.1 * TILE)
            self.assertTrue(enemy.statuses.has("root"))
        self.assertEqual((boss.x, boss.y), spot)
        self.assertLess(boss.hp, boss.max_hp)

    def test_spell_echo_repeats_once_at_half_strength(self):
        floor, hero, engine = hero_of("varazslo", spell_echo=3)
        steady(engine)
        target = foe(floor, hero, 3.0)
        plain = self.missile(engine, hero, target)
        engine.rng.random = lambda: 0.0
        self.assertAlmostEqual(self.missile(engine, hero, target), plain * 1.5, delta=1)

    def test_meteor_falls_after_its_warning(self):
        floor, hero, engine = hero_of("varazslo", meteor=3)
        steady(engine)
        target = foe(floor, hero, 6.0)
        use(engine, hero, "meteor", aim=(target.x, target.y))
        run(engine, 0.9)
        self.assertEqual(target.hp, target.max_hp)
        hp = hero.hp
        hero.x = target.x - TILE
        run(engine, 0.5)
        self.assertEqual(target.max_hp - target.hp, 8 * 4 + 2 * hero.stat_mod("INT"))
        self.assertEqual(hero.hp, hp)


class TestNekromantaAndWarlock(unittest.TestCase):
    def test_bones_or_blood_raise_a_skeleton(self):
        floor, hero, engine = hero_of("varazslo", "nekromanta", level=20)
        hero.hp = 500
        use(engine, hero, "raise_skeleton")
        self.assertEqual(hero.hp, 450)
        first = K.allies(engine, "skeleton")[0]
        self.assertEqual((first.max_hp, first.ac, first.attack.cooldown), (84, 5, 1.6))
        victim = foe(floor, hero, 3.0, hp=1)
        engine.apply_damage(victim, 9, "physical", hero)
        self.assertEqual(len(floor.remains), 1)
        hero.cooldowns.clear()
        use(engine, hero, "raise_skeleton")
        self.assertEqual((hero.hp, len(floor.remains)), (450, 0))
        hero.cooldowns.clear()
        self.assertFalse(engine.begin_ability("raise_skeleton"))    # two at most
        run(engine, 61.0)
        self.assertEqual(K.allies(engine, "skeleton"), [])

    def test_skeletons_fight_for_him_without_reward(self):
        floor, hero, engine = hero_of("varazslo", "nekromanta")
        K.raise_skeleton(engine, hero, (hero.x + TILE, hero.y))
        target = foe(floor, hero, 2.2)
        run(engine, 6.0)
        self.assertLess(target.hp, target.max_hp)
        xp = hero.xp
        bones = K.allies(engine, "skeleton")[0]
        engine.apply_damage(bones, 9999, "physical", target)
        self.assertEqual((hero.xp, K.allies(engine, "skeleton")), (xp, []))

    def test_bone_army_bond_and_leash(self):
        _floor, hero, engine = hero_of("varazslo", "nekromanta", level=30, bone_army=3,
                                       dark_bond=3)
        self.assertEqual(K.army_limit(hero), 4)
        bones = K.raise_skeleton(engine, hero, (hero.x + TILE, hero.y))
        self.assertEqual(bones.max_hp, int(114 * 1.2))
        bones.hp, bones.x = 10, hero.x + 11 * TILE
        engine.update(0.05)
        self.assertLess(hero.distance_tiles(bones), 4.0)
        use(engine, hero, "dark_bond")
        self.assertEqual(bones.hp, 10 + round(bones.max_hp * 0.45))

    def test_skeletons_take_the_stairs(self):
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("varazslo", seed=5)
        game.player.become_subclass("nekromanta")
        bones = K.raise_skeleton(game.engine, game.player, (game.player.x, game.player.y))
        run(game.engine, 5.0)
        game.load_floor(2)
        self.assertEqual(K.allies(game.engine, "skeleton"), [bones])
        self.assertAlmostEqual(bones.expires - game.engine.time, 55.0, delta=0.2)
        self.assertEqual(game.levels[1].allies, [])

    def test_skeletons_stay_in_their_own_game(self):
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        with tempfile.TemporaryDirectory() as folder:
            game.start_new_game("harcos", seed=6)
            other = save_game(game, 1, Path(folder))
            for begin in (lambda: load_game_file(game, other),
                          lambda: game.start_new_game("koborlo", seed=7)):
                game.start_new_game("varazslo", seed=5)
                game.player.become_subclass("nekromanta")
                K.raise_skeleton(game.engine, game.player, (game.player.x, game.player.y))
                begin()
                self.assertEqual(game.level.allies, [])
                self.assertFalse([e for e in game.level.entities
                                  if getattr(e, "ally_kind", "") == "skeleton"])

    def test_soul_servants_rise_from_kills(self):
        floor, hero, engine = hero_of("varazslo", "nekromanta", soul_servants=3)
        engine.rng.random = lambda: 0.3
        for _ in range(4):
            engine.apply_damage(foe(floor, hero, 3.0, hp=1), 9, "physical", hero)
        self.assertEqual(len(K.allies(engine, "servant")), 2)
        run(engine, 20.5)
        self.assertEqual(K.allies(engine, "servant"), [])

    def test_bone_blast(self):
        floor, hero, engine = hero_of("varazslo", "nekromanta", bone_blast=3)
        near, far = foe(floor, hero, 5.0), foe(floor, hero, 9.0)
        bones = K.raise_skeleton(engine, hero, (hero.x + 4 * TILE, hero.y))
        use(engine, hero, "bone_blast", aim=(near.x, near.y))
        self.assertEqual(near.max_hp - near.hp, bones.max_hp // 2)
        self.assertEqual((far.hp, K.allies(engine, "skeleton")), (far.max_hp, []))

    def test_soul_mark_feeds_the_warlock(self):
        floor, hero, engine = hero_of("varazslo", "warlock", level=30)
        hero.hp = 500
        target = foe(floor, hero)
        engine.apply_damage(target, 100, "physical", hero)
        self.assertEqual(hero.hp, 500)
        target.statuses.add(make_effect("soul_mark"))
        engine.apply_damage(target, 100, "physical", hero)
        self.assertEqual(hero.hp, 540)
        engine.apply_damage(target, 100, "arcane", hero)
        self.assertEqual(hero.hp, 540)                  # spells need Lélekszívó
        for _ in range(3):
            hero.learn_talent("soul_siphon")
        engine.apply_damage(target, 100, "arcane", hero)
        self.assertEqual(hero.hp, 556)

    def test_soul_mark_chance_and_who_has_a_soul(self):
        floor, hero, engine = hero_of("varazslo", "warlock", level=20)
        marks = 0
        target = foe(floor, hero, 3.0)
        for _ in range(600):
            target.statuses.clear_all()
            K.spell_hit(engine, hero, target)
            marks += target.statuses.has("soul_mark")
        self.assertTrue(0.36 < marks / 600 < 0.46, marks)
        skeleton = foe(floor, hero, 3.0, key="skeleton")
        engine.rng.random = lambda: 0.0
        K.spell_hit(engine, hero, skeleton)
        self.assertFalse(skeleton.statuses.has("soul_mark"))

    def test_soul_eater_feeds_and_triggers_meal_talents(self):
        floor, hero, engine = hero_of("varazslo", "warlock", soul_eater=3, empowering_meal=1)
        hero.hunger = 200.0
        target = foe(floor, hero, hp=50)
        target.statuses.add(make_effect("soul_mark"))
        engine.apply_damage(target, 40, "physical", hero)
        self.assertAlmostEqual(hero.hunger, 160.0)
        engine.rng.random = lambda: 0.0
        engine.apply_damage(target, 40, "physical", hero)
        self.assertEqual(hero.t.meal_spells, 3)

    def test_hex_weakens_marks_and_ticks_four_times(self):
        floor, hero, engine = hero_of("varazslo", "warlock", hex=3)
        engine.roller.die = lambda sides: (sides + 1) // 2
        target = foe(floor, hero, 5.0)
        use(engine, hero, "hex", target)
        self.assertTrue(target.statuses.has("soul_mark"))
        self.assertEqual(engine.apply_damage(hero, 100, "physical", target), 65)
        run(engine, 9.0)
        self.assertEqual(target.max_hp - target.hp, 4 * 3 * 2)
        self.assertEqual(engine.apply_damage(hero, 100, "physical", target), 100)


class TestKoborlo(unittest.TestCase):
    def shot(self, engine, hero, target):
        before = target.hp
        hero.facing = (1.0, 0.0)
        hero.attack_cooldown = 0.0
        self.assertTrue(engine.player_attack(target))
        run(engine, 1.2)
        return before - target.hp

    def test_natures_bounty_hides_fruit_in_the_grass(self):
        floor, hero, engine = hero_of("koborlo", natures_bounty=2)
        self.assertEqual(hero.ration_stock, 6)
        for step in range(400):
            K.grass_trampled(engine, hero, 5, 5)
        self.assertEqual(sum(item.key == "fruit" for item in floor.items), 6)

    def test_survivalists_intuition(self):
        floor, hero, engine = hero_of("koborlo", survivalists_intuition=1)
        self.assertEqual(K.gear_id_rate(hero, "bow+1"), 3.0)
        self.assertEqual(K.gear_id_rate(hero, "sword+1"), 1.0)
        hero.learn_talent("survivalists_intuition")
        hero.weapon_key = "bow+1"
        self.shot(engine, hero, foe(floor, hero, 3.0))
        self.assertTrue(hero.gear_fully_identified("bow+1"))

    def test_followup_strike(self):
        floor, hero, engine = hero_of("koborlo", followup_strike=2)
        steady(engine)
        target = foe(floor, hero)
        hero.weapon_key = "dagger"
        plain = blow(engine, hero, target)
        hero.weapon_key = "shortbow"
        self.shot(engine, hero, target)
        hero.weapon_key = "dagger"
        self.assertEqual([blow(engine, hero, target) - plain for _ in range(2)], [3, 0])

    def test_evasive_hop_shoots_and_backs_off(self):
        floor, hero, engine = hero_of("koborlo", evasive_hop=2)
        target = foe(floor, hero, 1.5)
        x = hero.x
        self.assertTrue(use(engine, hero, "evasive_hop", wait=0.6))
        self.assertAlmostEqual((x - hero.x) / TILE, 4.0, delta=0.3)
        self.assertLess(target.hp, target.max_hp)

    def test_natures_aid_and_invigorating_meal(self):
        _floor, hero, engine = hero_of("koborlo", natures_aid=2, invigorating_meal=2)
        base = hero.ac_eff
        K.grass_trampled(engine, hero, 5, 5)
        R.meal_eaten(engine, hero)
        self.assertEqual(hero.ac_eff, base - 2)
        self.assertAlmostEqual(hero.speed_multiplier, 1.6)
        run(engine, 5.1)
        self.assertEqual((hero.ac_eff, hero.speed_multiplier), (base, 1.0))

    def test_thrown_weapons_last_longer(self):
        _floor, hero, _engine = hero_of("koborlo", "vador", durable_projectiles=2)
        self.assertEqual((hero.thrown_max("trident"), hero.thrown_max("tipped_dart")), (14, 3))
        _floor, hero, _engine = hero_of("koborlo", "vador", durable_tips=3)
        self.assertEqual((hero.thrown_max("trident"), hero.thrown_max("tipped_dart")), (8, 8))

    def test_heightened_senses(self):
        floor, hero, engine = hero_of("koborlo", heightened_senses=2)
        near, far = foe(floor, hero, 2.8), foe(floor, hero, 4.0)
        engine.update(0.05)
        self.assertEqual(hero.t.sensed, (near,))
        self.assertTrue(far.alive)

    def test_triple_shot(self):
        floor, hero, engine = hero_of("koborlo", triple_shot=2)
        steady(engine)
        target = foe(floor, hero, 1.5)
        use(engine, hero, "triple_shot", target, wait=0.5)
        dice = hero.attack_style().dice
        each = round(((dice.sides + 1) // 2 + dice.bonus) * 0.70)
        self.assertEqual(target.max_hp - target.hp, 3 * each)

    def test_seer_shot_shows_a_far_place_and_its_traps(self):
        floor, hero, engine = hero_of("koborlo", seer_shot=1)
        tx, ty = int(hero.x // TILE) + 13, int(hero.y // TILE)
        if not floor.in_bounds(tx, ty):
            tx = int(hero.x // TILE) - 13
        floor.hero_sight = 10
        engine.update(0.05)
        self.assertNotIn((tx, ty), floor.visible)
        hero.facing = (1.0 if tx > hero.x // TILE else -1.0, 0.0)
        engine.begin_ability("seer_shot", aim=((tx + 0.5) * TILE, (ty + 0.5) * TILE))
        run(engine, 0.4)
        self.assertIn((tx, ty), floor.visible)
        run(engine, 5.0)
        self.assertNotIn((tx, ty), floor.visible)

    def test_strong_string_and_predator(self):
        floor, hero, engine = hero_of("koborlo", strong_string=3)
        steady(engine)
        dice = hero.attack_style().dice
        plain = (dice.sides + 1) // 2 + dice.bonus
        self.assertEqual(self.shot(engine, hero, foe(floor, hero, 3.0)), round(plain * 1.24))
        floor, hero, engine = hero_of("koborlo", predator=3)
        steady(engine)
        target = foe(floor, hero, 3.0)
        self.assertEqual(self.shot(engine, hero, target), plain)
        target.hp = 1500
        self.assertEqual(self.shot(engine, hero, target), round(plain * 1.35))
        hero.moving, hero.facing = True, (1.0, 0.0)
        engine.update(0.05)
        self.assertAlmostEqual(hero.speed_multiplier, 1.20)

    def test_born_hunter(self):
        floor, hero, engine = hero_of("koborlo", born_hunter=3)
        steady(engine)
        target = foe(floor, hero, 3.0)
        plain = self.shot(engine, hero, target)
        use(engine, hero, "hunters_mark", target)
        self.assertEqual(self.shot(engine, hero, target), plain + 7)
        engine.apply_damage(target, 99999, "physical", hero)
        self.assertTrue(hero.ability_ready("hunters_mark"))

    def test_thorn_net_holds_and_bleeds(self):
        floor, hero, engine = hero_of("koborlo", thorn_net=3)
        inside, outside = foe(floor, hero, 5.0), foe(floor, hero, 9.0)
        use(engine, hero, "thorn_net", aim=(inside.x, inside.y), wait=0.7)
        self.assertTrue(inside.statuses.has("root") and inside.statuses.has("bleed"))
        self.assertLess(inside.hp, inside.max_hp)
        self.assertEqual(outside.hp, outside.max_hp)

    def test_arrow_rain_has_six_waves(self):
        floor, hero, engine = hero_of("koborlo", arrow_rain=3)
        steady(engine)
        target = foe(floor, hero, 6.0)
        use(engine, hero, "arrow_rain", aim=(target.x, target.y), wait=3.2)
        dice = hero.attack_style().dice
        wave = max(1, round(((dice.sides + 1) // 2 + dice.bonus) * 0.65))
        self.assertEqual(target.max_hp - target.hp, 6 * wave)

    def test_every_third_shot_pierces_four(self):
        floor, hero, engine = hero_of("koborlo", piercing_shot=3)
        line = [foe(floor, hero, 2.0 + n) for n in range(5)]
        for _ in range(2):
            self.shot(engine, hero, line[0])
        self.assertEqual([e.hp < e.max_hp for e in line], [True] + [False] * 4)
        self.shot(engine, hero, line[0])
        self.assertEqual([e.hp < e.max_hp for e in line], [True] * 4 + [False])


class TestVadorAndMesterlovesz(unittest.TestCase):
    def grass(self, floor, hero, tiles=0):
        tile = int(hero.x // TILE) + tiles, int(hero.y // TILE)
        self.assertTrue(floor.grow_grass(*tile) or tile in floor.vegetation_blocks)

    def test_the_warden_sees_through_grass_and_breathes_in_it(self):
        floor, hero, engine = hero_of("koborlo", "vador")
        self.grass(floor, hero)
        target = foe(floor, hero, 7.0)
        floor.grow_grass(int(target.x // TILE), int(target.y // TILE))
        engine.update(0.05)
        self.assertTrue(floor.target_visible_px(hero.x, hero.y, target.x, target.y))
        for kind in ("toxic", "corrosive", "paralytic", "fire"):
            engine.ground_effects.append(dict(
                kind=kind, x=hero.x, y=hero.y, radius=2 * TILE, age=0.0, life=5.0,
                interval=0.5, inside=set(), color=(1, 2, 3)))
        run(engine, 2.0)
        self.assertEqual((hero.hp, hero.statuses.effects), (hero.max_hp, {}))

    def test_overgrowth_grows_and_roots(self):
        floor, hero, engine = hero_of("koborlo", "vador")
        target = foe(floor, hero, 5.0)
        use(engine, hero, "overgrowth", aim=(target.x, target.y))
        self.assertGreaterEqual(len(floor.vegetation_blocks), 8)
        self.assertTrue(target.statuses.has("root"))

    def test_barkskin_fades(self):
        floor, hero, engine = hero_of("koborlo", "vador", barkskin=3)
        self.grass(floor, hero)
        engine.update(0.05)
        self.assertAlmostEqual(hero.t.bark, 9.0)
        taken = [20 - K.absorb_with_bark(engine, hero, 20) for _ in range(300)]
        self.assertEqual((min(taken), max(taken)), (0, 9))
        run(engine, 9.2)
        self.assertEqual(hero.t.bark, 0.0)

    def test_shielding_dew_only_when_unhurt(self):
        _floor, hero, _engine = hero_of("koborlo", "vador", hp=200, shielding_dew=3)
        for _ in range(40):
            K.dew_at_full_health(hero, 10)
        self.assertEqual(int(hero.barrier), 120)
        hero.barrier, hero.hp = 0, 150
        self.assertEqual(K.dew_at_full_health(hero, 10), 0)

    def test_forest_wrath_needs_grass(self):
        floor, hero, engine = hero_of("koborlo", "vador", forest_wrath=3)
        target = foe(floor, hero, 3.0)
        use(engine, hero, "forest_wrath")
        engine.rng.random = lambda: 0.0
        shoot = TestKoborlo.shot
        shoot(self, engine, hero, target)
        self.assertFalse(target.statuses.has("poison"))
        self.grass(floor, hero)
        shoot(self, engine, hero, target)
        self.assertTrue(target.statuses.has("poison"))

    def test_what_a_sniper_may_hold(self):
        _floor, hero, engine = hero_of("koborlo", "mesterlovesz")
        for key in ("sword", "dagger", "sling", "heavy_crossbow", "longbow+2"):
            hero.add_item(key)
            self.assertEqual(hero.equip(key), key)
        for key in ("greatsword", "quarterstaff", "dart", "wand"):
            hero.add_item(key)
            self.assertEqual(hero.equip(key), "", key)
        hero.weapon_key = "sword"
        for _ in range(12):
            hero.swap_weapon()
            self.assertTrue(K.sniper_allows(hero.weapon_key), hero.weapon_key)
        self.assertFalse(engine.throw_weapon("dart", (hero.x + 90, hero.y)))

    def test_choosing_the_sniper_puts_a_greatsword_away(self):
        _floor, hero, _engine = hero_of("koborlo")
        hero.add_item("greatsword")
        hero.weapon_key = "greatsword"
        hero.become_subclass("mesterlovesz")
        self.assertTrue(K.sniper_allows(hero.weapon_key))
        self.assertNotEqual(hero.weapon_key, "greatsword")
        self.assertEqual(hero.item_count("greatsword"), 1)

    def mark(self, engine, hero, target):
        hero.cooldowns.clear()
        self.assertTrue(use(engine, hero, "aimed_shot", target, wait=0.5))
        self.assertTrue(target.statuses.has("sniper_mark"))
        self.assertGreater(hero.cooldowns["aimed_shot"], 0.0)
        self.assertTrue(hero.ability_ready("aimed_shot"))

    def test_the_mark_pays_for_one_special_shot(self):
        for weapon, share in (("shortbow", 2 / 3), ("sling", 1.5), ("crossbow", None)):
            floor, hero, engine = hero_of("koborlo", "mesterlovesz")
            steady(engine)
            hero.add_item(weapon)
            hero.weapon_key = weapon
            target = foe(floor, hero, 4.0, flat_dr=50)      # shots ignore armour
            self.mark(engine, hero, target)
            before = target.hp
            hero.facing = (1.0, 0.0)
            self.assertTrue(engine.begin_ability("aimed_shot", target=target))
            run(engine, 2.4)
            dice = hero.attack_style().dice
            plain = (dice.sides + 1) // 2 + dice.bonus
            if share is None:
                share = 1.2 * 1.125 ** (hero.distance_tiles(target) - 1)
            self.assertAlmostEqual(before - target.hp, plain * share, delta=1.6)
            self.assertFalse(target.statuses.has("sniper_mark"))
            self.assertFalse(engine.begin_ability("aimed_shot", target=target))

    def test_farsight(self):
        floor, hero, engine = hero_of("koborlo", "mesterlovesz", farsight=3)
        engine.update(0.05)
        self.assertEqual(floor.hero_sight, 17)

    def test_shared_enchantment(self):
        floor, hero, engine = hero_of("koborlo", "mesterlovesz", shared_enchantment=3)
        from game.data.items import enchantment_of, with_enchantment
        bow = with_enchantment("shortbow", "vampiric")
        self.assertIsNotNone(enchantment_of(bow))
        hero.add_item(bow)
        hero.add_item("dagger")
        hero.weapon_key = "dagger"
        used = []
        engine._proc_enchantment = lambda a, t, d, key=None: used.append(key)
        strike(engine, hero, foe(floor, hero))
        self.assertIn(bow, used)

    def test_steady_breath(self):
        floor, hero, engine = hero_of("koborlo", "mesterlovesz", steady_breath=3)
        steady(engine)
        target = foe(floor, hero, 3.0)
        hero.moving = True
        moving = TestKoborlo.shot(self, engine, hero, target)
        hero.moving = False
        run(engine, 1.1)
        self.assertEqual(TestKoborlo.shot(self, engine, hero, target), round(moving * 1.3))

    def test_headshot_and_its_interruption(self):
        floor, hero, engine = hero_of("koborlo", "mesterlovesz", headshot=3)
        steady(engine)
        target = foe(floor, hero, 8.0)
        use(engine, hero, "headshot", target)
        dice = hero.attack_style().dice
        self.assertEqual(target.max_hp - target.hp,
                         round(((dice.sides + 1) // 2 + dice.bonus) * 3.5))
        hero.cooldowns.clear()
        engine.begin_ability("headshot", target=target)
        run(engine, 0.5)
        engine.apply_damage(hero, 5, "physical", target)
        self.assertIsNone(hero.pending)
        self.assertLess(hero.cooldowns["headshot"], 15.1)


class TestTheMask(unittest.TestCase):
    def test_every_class_can_use_it_and_an_old_mask_still_works(self):
        for cls in CLASS_ORDER:
            game = Game(seed=5)
            self.addCleanup(game.audio.shutdown)
            game.start_new_game(cls, seed=5)
            game.player.level = 12
            game.player.add_item("tengu_mask")
            game._use_tengu_mask()
            self.assertIsNotNone(game.popup, cls)
            game._on_mask_choice(subclass_choices(cls)[1].key)
            self.assertEqual(game.player.item_count("tengu_mask"), 0)
            self.assertGreaterEqual(game.player.usable_talent_points(), 11)


if __name__ == "__main__":
    unittest.main()
