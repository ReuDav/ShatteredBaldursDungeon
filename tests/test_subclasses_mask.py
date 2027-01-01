"""Tengu mask, Gladiator combos and Kensai (proficiency + Kai) regression tests."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.bosses.tengu import Tengu  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.gladiator import (COMBO_DEFS, COMBO_TIMEOUT, combo_ready,  # noqa: E402
                                 perform_combo, unlocked_combos)
from game.core.player import Player  # noqa: E402
from game.core.save_txt import apply_save, parse_save, serialize_game  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import FLOOR, WALL, Level  # noqa: E402
from game.data.abilities import ABILITIES, CLASS_ABILITIES  # noqa: E402
from game.data.classes import (CLASS_ORDER, HERO_CLASSES,  # noqa: E402
                               SUBCLASSES, hero_class)
from game.data.items import (CONSUMABLES, PROFICIENCY_CATEGORIES,  # noqa: E402
                             PROFICIENCY_LEVEL_STEPS, PROFICIENCY_MAX,
                             PROFICIENCY_RANKS, WEAPONS, item_category,
                             item_visual, proficiency_category,
                             proficiency_rank)
from game.data.zones import zone_for  # noqa: E402
from game.data.items import WEAPONS, upgrade_damage
from game.game import Game  # noqa: E402
from game.render3d.models import build_model  # noqa: E402


def open_level():
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(hero_class=None, seed=7):
    level = open_level()
    player = Player(*level.start, hero_class)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


def dummy(engine, x, y, hp=500):
    monster = Monster(x, y, name="Gyakorlóbábú", team="enemy", max_hp=hp, ac=10,
                      thac0=20, attack=None, ai_kind="stationary", sprite="dummy")
    engine.level.entities.append(monster)
    return monster


def run_for(engine, seconds, dt=0.05):
    for _ in range(int(math.ceil(seconds / dt))):
        engine.update(dt)


def headless_game(hero="harcos", seed=5):
    game = Game(seed=seed)
    game.start_new_game(hero, seed=seed)
    return game


def become(game, subclass):
    game.player.add_item("tengu_mask", 1)
    game._use_item("tengu_mask")
    game._popup_choice(subclass)


class TestTenguMask(unittest.TestCase):
    def test_exactly_four_base_classes_and_mask_subclasses(self):
        self.assertEqual(len(HERO_CLASSES), 4)
        self.assertEqual(set(CLASS_ORDER), set(HERO_CLASSES))
        self.assertEqual(set(SUBCLASSES), {"gladiator", "kensai",
                                           "bergyilkos", "szabadfuto",
                                       "vador", "mesterlovesz",
                                       "nekromanta", "warlock"})
        self.assertNotIn("gladiator", HERO_CLASSES)
        self.assertNotIn("kensai", HERO_CLASSES)
        self.assertEqual(hero_class("gladiator").parent, "harcos")
        self.assertEqual(hero_class("kensai").parent, "harcos")

    def test_mask_item_has_its_own_model_and_is_a_consumable(self):
        self.assertIn("tengu_mask", CONSUMABLES)
        self.assertEqual(item_category("tengu_mask"), "consumable")
        self.assertEqual(item_visual("tengu_mask"), "item_tengu_mask")
        mesh = build_model("item_tengu_mask", (190, 194, 204))
        # Light, hollow, and with the same black T that Tengu wears.
        self.assertLess(len(mesh.faces), 80)
        self.assertGreaterEqual(sum(sum(f.color) < 80 for f in mesh.faces), 6)
        self.assertIn((222, 232, 232), {tuple(f.color) for f in mesh.faces})

    def test_tengu_drops_mask_on_the_exact_death_tile(self):
        level, player, engine = fresh_engine()
        tx, ty = 10, 10
        tengu = Tengu((tx + 0.5) * TILE, (ty + 0.5) * TILE, floor=10)
        level.entities.append(tengu)
        engine._on_death(tengu, player)
        masks = [item for item in level.items if item.key == "tengu_mask"]
        self.assertEqual(len(masks), 1)
        self.assertEqual(int(masks[0].x // TILE), tx)
        self.assertEqual(int(masks[0].y // TILE), ty)
        self.assertAlmostEqual(masks[0].x, (tx + 0.5) * TILE, delta=1.0)
        self.assertAlmostEqual(masks[0].y, (ty + 0.5) * TILE, delta=1.0)

    def test_mask_choice_is_final_and_the_mask_vanishes(self):
        game = headless_game()
        player = game.player
        player.add_item("tengu_mask", 2)
        game._use_item("tengu_mask")
        self.assertIsNotNone(game.popup)
        actions = [action for action, _label in game.popup["buttons"]]
        self.assertIn("gladiator", actions)
        self.assertIn("kensai", actions)
        game._popup_choice("gladiator")
        self.assertEqual(player.hero_class, "gladiator")
        self.assertEqual(player.class_name, "Gladiátor")
        self.assertEqual(player.sprite, "player_harcos")
        self.assertEqual(player.item_count("tengu_mask"), 1)
        # The decision cannot be overwritten by the second mask.
        game.popup = None
        game._use_item("tengu_mask")
        self.assertIsNone(game.popup)
        self.assertEqual(player.hero_class, "gladiator")
        # Esc / cancel never picks a class and does not consume the mask.
        game2 = headless_game()
        game2.player.add_item("tengu_mask", 1)
        game2._use_item("tengu_mask")
        game2._popup_choice("cancel")
        self.assertEqual(game2.player.hero_class, "harcos")
        self.assertEqual(game2.player.item_count("tengu_mask"), 1)

    def test_kensai_takes_off_armor_and_helmet_and_has_zero_ac(self):
        game = headless_game()
        player = game.player
        self.assertEqual(player.armor_key, "cloth")
        self.assertIsNone(player.helm_key)
        player.add_item("horned_helmet", 1)
        self.assertEqual(player.equip("horned_helmet"), "horned_helmet")
        self.assertEqual(player.helm_key, "horned_helmet")
        self.assertNotEqual(player.ac_eff, 0)
        become(game, "kensai")
        self.assertEqual(player.hero_class, "kensai")
        self.assertEqual(player.class_name, "Kensai")
        self.assertEqual(player.armor_key, "")
        self.assertIsNone(player.helm_key)
        self.assertEqual(player.ac_eff, 0)
        # The removed pieces stay in the backpack, not on the hero.
        self.assertGreaterEqual(player.item_count("cloth"), 1)
        self.assertGreaterEqual(player.item_count("horned_helmet"), 1)
        game.show_inventory = True
        surface = pygame.Surface((1280, 720))
        game.hud.draw(surface, game, (0, 0))
        self.assertTrue(game.hud.kensai_slots, "Kensai armour slots need a red X")
        labels = [label for _rect, label in game.hud.kensai_slots]
        self.assertEqual(set(labels), {"Páncél", "Sisak"})

    def test_kensai_equip_is_blocked_with_message_and_popup(self):
        game = headless_game()
        become(game, "kensai")
        game.proficiency_menu = False
        game.paused = False
        player = game.player
        reason = player.equip_block_reason("plate")
        self.assertIn("Kensai nem hordhat páncélt vagy sisakot", reason)
        self.assertEqual(player.equip("plate"), "")
        self.assertNotEqual(player.armor_key, "plate")
        player.add_item("horned_helmet", 1)
        self.assertEqual(player.equip("horned_helmet"), "")
        self.assertIsNone(player.helm_key)
        # Clicking a blocked row in the backpack opens the popup.
        player.add_item("leather", 1)
        self.assertFalse(game._equip_from_backpack("leather"))
        self.assertIsNotNone(game.popup)
        self.assertIn("Kensai", game.popup["title"])
        self.assertIn("nem hordhat páncélt vagy sisakot", game.popup["text"])

    def test_mask_only_asks_and_never_chooses(self):
        game = headless_game("varazslo")
        game.player.add_item("tengu_mask", 1)
        game._use_item("tengu_mask")
        self.assertEqual([key for key, _name in game.popup["buttons"]],
                         ["nekromanta", "warlock", "cancel"])
        self.assertEqual(game.player.hero_class, "varazslo")


class TestGladiator(unittest.TestCase):
    def test_combo_defs_are_seven(self):
        self.assertEqual(len(COMBO_DEFS), 7)

    def test_landed_hits_build_combo_and_every_third_unlocks_next(self):
        level, player, engine = fresh_engine()
        self.assertTrue(player.become_subclass("gladiator"))
        target = dummy(engine, player.x + TILE, player.y, hp=5000)
        engine.roller.d20 = lambda: 20
        style = player.attack_style()
        self.assertEqual(unlocked_combos(0), 0)
        self.assertFalse(combo_ready(player, 0))
        for expected in (1, 2, 3):
            engine._melee_attack(player, target, style)
            self.assertEqual(player.combo_stacks, expected)
            self.assertAlmostEqual(player.combo_timer, COMBO_TIMEOUT, places=2)
        self.assertEqual(unlocked_combos(player.combo_stacks), 1)
        self.assertTrue(combo_ready(player, 0))
        self.assertFalse(combo_ready(player, 1))
        for _ in range(3):
            engine._melee_attack(player, target, style)
        self.assertEqual(unlocked_combos(player.combo_stacks), 2)
        self.assertTrue(combo_ready(player, 1))
        self.assertFalse(combo_ready(player, 2))

    def test_combo_expires_after_7_5_seconds_without_a_hit(self):
        level, player, engine = fresh_engine()
        player.become_subclass("gladiator")
        player.register_combo_hit()
        player.register_combo_hit()
        player.register_combo_hit()
        player.tick_cooldowns(7.4)
        self.assertEqual(player.combo_stacks, 3)
        player.tick_cooldowns(0.2)
        self.assertEqual(player.combo_stacks, 0)

    def test_using_a_combo_resets_the_counter_and_deals_damage(self):
        level, player, engine = fresh_engine()
        player.become_subclass("gladiator")
        target = dummy(engine, player.x + TILE, player.y, hp=5000)
        engine.roller.d20 = lambda: 20
        player.combo_stacks = 6
        player.combo_timer = COMBO_TIMEOUT
        self.assertTrue(perform_combo(engine, 1))
        self.assertLess(target.hp, 5000)
        self.assertEqual(player.combo_stacks, 0)
        self.assertEqual(player.combo_timer, 0.0)

    def test_locked_combo_is_not_usable(self):
        level, player, engine = fresh_engine()
        player.become_subclass("gladiator")
        dummy(engine, player.x + TILE, player.y)
        player.combo_stacks = 3
        self.assertFalse(perform_combo(engine, 2))
        self.assertEqual(player.combo_stacks, 3)

    def test_combo_key_shortcut_and_hud_bar(self):
        game = headless_game()
        become(game, "gladiator")
        game.proficiency_menu = False
        game.paused = False
        player = game.player
        target = dummy(game.engine, player.x + TILE, player.y, hp=5000)
        game.engine.roller.d20 = lambda: 20
        player.combo_stacks = 3
        player.combo_timer = 7.5
        game._on_key(pygame.K_1)
        self.assertEqual(player.combo_stacks, 0)
        self.assertLess(target.hp, 5000)
        # HUD draws the combo bar with seven clickable 1-7 slots.
        surface = pygame.Surface((1280, 720))
        game.hud.draw(surface, game, (0, 0))
        self.assertEqual(len(game.hud.combo_rects), 7)


class TestKensai(unittest.TestCase):
    def test_kai_replaces_power_strike_with_the_right_timing(self):
        ability = ABILITIES["kai"]
        self.assertEqual(ability.cooldown, 75.0)
        self.assertEqual(ability.status_duration, 10.0)
        self.assertEqual(CLASS_ABILITIES["kensai"][0], "kai")
        player = Player(0, 0, "kensai")
        self.assertIn("kai", player.abilities)
        self.assertNotIn("power_strike", player.abilities)
        self.assertEqual(ABILITIES["power_strike"].cooldown, 6.0)

    def test_kai_activation_writes_red_shout_and_starts_10s_buff(self):
        level, player, engine = fresh_engine()
        player.become_subclass("kensai")
        self.assertTrue(engine.begin_ability("kai"))
        self.assertEqual(player.cooldowns["kai"], 75.0)
        run_for(engine, 0.25)
        self.assertTrue(player.statuses.has("kai"))
        effect = player.statuses.get("kai")
        self.assertAlmostEqual(effect.remaining, 10.0, delta=0.4)
        shouts = [f for f in engine.floating if f.text == "KAI!!!"]
        self.assertTrue(shouts, "Kai must write a red KAI!!! message")
        self.assertEqual(tuple(shouts[0].color), (226, 38, 38))

    def test_kai_deals_the_upper_limit_of_upgraded_weapon_damage(self):
        level, player, engine = fresh_engine()
        player.become_subclass("kensai")
        player.set_weapon_upgrade("dagger", 3)
        self.assertTrue(player.equip("dagger+3"))
        target = dummy(engine, player.x + TILE, player.y, hp=5000)
        engine.roller.d20 = lambda: 20
        player.statuses.add(make_effect("kai", duration=10.0))
        style = player.attack_style()
        engine._melee_attack(player, target, style)
        expected = (style.dice.count * style.dice.sides + style.dice.bonus
                    + player.damage_bonus())
        self.assertEqual(5000 - target.hp, expected)
        # Sanity: the dagger +3 band's upper limit is used, not a random roll.
        self.assertEqual(expected, 5 + upgrade_damage(WEAPONS["dagger"], 3) + player.damage_bonus())

    def test_kai_uses_max_while_normal_hits_roll(self):
        level, player, engine = fresh_engine()
        player.become_subclass("kensai")
        target = dummy(engine, player.x + TILE, player.y, hp=5000)
        engine.roller.d20 = lambda: 20
        # Always roll the minimum (all ones on the damage die).
        engine.roller.roll = lambda count, sides, bonus=0: type(
            "Roll", (), {"total": count + bonus})()
        style = player.attack_style()
        highest = (style.dice.count * style.dice.sides + style.dice.bonus
                   + player.damage_bonus())
        player.statuses.add(make_effect("kai", duration=10.0))
        engine._melee_attack(player, target, style)
        self.assertEqual(5000 - target.hp, highest)
        player.statuses.remove("kai")
        before = target.hp
        engine._melee_attack(player, target, style)
        self.assertLess(before - target.hp, highest)

    def test_proficiency_points_come_from_mask_and_levels_10_15_20_25_30(self):
        self.assertEqual(PROFICIENCY_LEVEL_STEPS, (10, 15, 20, 25, 30))
        game = headless_game()
        player = game.player
        # Before the mask no points are given on level up.
        player.gain_xp(1800, game.engine.roller)
        self.assertEqual(player.proficiency_points, 0)
        game.player = Player(0, 0, "harcos")
        become(game, "kensai")
        player = game.player
        # The mask always grants exactly 2 points and opens the popup.
        self.assertEqual(player.proficiency_points, 2)
        self.assertTrue(game.proficiency_menu)
        # Spend both mask points.
        self.assertTrue(game._allocate_proficiency("large_sword"))
        self.assertTrue(game._allocate_proficiency("large_sword"))
        self.assertFalse(game.proficiency_menu)
        self.assertEqual(player.proficiency_points, 0)
        # Level 5 grants nothing any more (level 4 needs 25 XP to reach 5).
        player.level = 4
        player.xp = 45
        player.gain_xp(25, game.engine.roller, game.log)  # -> level 5 (70 XP)
        self.assertEqual(player.level, 5)
        self.assertEqual(player.proficiency_points, 0)
        # Levels 10, 15, 20, 25 and 30 each grant one point.
        from unittest.mock import patch
        for target in (10, 15, 20, 25, 30):
            player.level = target - 1
            player.xp = 0
            with patch("game.core.player.level_for_xp", return_value=target):
                player.gain_xp(1, game.engine.roller, game.log)
            self.assertEqual(player.level, target)
            self.assertEqual(player.proficiency_points, 1, target)
            self.assertTrue(player.proficiency_pending)
            # The pending popup opens on the next game update.
            game.proficiency_menu = False
            game.paused = False
            game.update(0.01)
            self.assertTrue(game.proficiency_menu, target)
            # Spending the new point closes the popup again.  The three
            # categories each hold at most 5 points, so pick one with room.
            for cat, _name in PROFICIENCY_CATEGORIES:
                if player.weapon_proficiency.get(cat, 0) < 5:
                    self.assertTrue(game._allocate_proficiency(cat), target)
                    break
            self.assertEqual(player.proficiency_points, 0)
            self.assertFalse(game.proficiency_menu)
        # A level that is not in the list (e.g. 35) grants no extra point.
        player.level = 34
        with patch("game.core.player.level_for_xp", return_value=35):
            player.gain_xp(1, game.engine.roller, game.log)
        self.assertEqual(player.level, 35)
        self.assertEqual(player.proficiency_points, 0)

    def test_proficiency_rank_names(self):
        self.assertEqual(PROFICIENCY_RANKS,
                         ("Kezdő", "Tanonc", "Gyakorlott",
                          "Haladó", "Mester", "Nagymester"))
        for level, name in enumerate(PROFICIENCY_RANKS):
            self.assertEqual(proficiency_rank(level), name)
        self.assertEqual(proficiency_rank(99), "Nagymester")

    def test_proficiency_max_five_and_bonuses(self):
        player = Player(0, 0, "kensai")
        player.proficiency_points = 7
        for level in range(1, PROFICIENCY_MAX + 1):
            self.assertEqual(player.spend_proficiency_point("large_sword"), level)
            self.assertEqual(player.proficiency_accuracy_pct("war_hammer"), 0)
        self.assertEqual(player.proficiency_level("longsword"), PROFICIENCY_MAX)
        self.assertEqual(player.spend_proficiency_point("large_sword"), 0)
        self.assertEqual(player.proficiency_points, 2)
        self.assertEqual(player.proficiency_accuracy_pct("longsword"), 30)
        self.assertEqual(player.proficiency_hit_bonus("longsword"), 6)
        self.assertEqual(player.effective_thac0("longsword"),
                         player.thac0 - 6)
        self.assertAlmostEqual(player.proficiency_crit_chance("longsword"), 0.3)
        self.assertEqual(player.proficiency_defense("longsword"), 3)
        self.assertLessEqual(player.accuracy_pct(30), 0.95)
        self.assertAlmostEqual(player.accuracy_pct(30), 0.95)
        # Another category (blunt) has no points, so it keeps the base THAC0.
        self.assertEqual(player.effective_thac0("war_hammer"), player.thac0)
        self.assertLessEqual(player.accuracy_pct(0), 0.95)

    def test_every_weapon_has_a_proficiency_category(self):
        valid = {cat for cat, _name in PROFICIENCY_CATEGORIES}
        self.assertEqual([name for _cat, name in PROFICIENCY_CATEGORIES],
                         ["Nagy kardok", "Kis kardok", "Fejszék", "Zúzófegyverek",
                          "Tüskés fegyverek", "Szálfegyverek", "Íjak", "Hajítófegyverek"])
        for key in WEAPONS:
            self.assertIn(proficiency_category(key), valid, key)

    def test_proficiency_popup_hud_and_allocation_click(self):
        game = headless_game()
        become(game, "kensai")
        self.assertTrue(game.proficiency_menu)
        surface = pygame.Surface((1280, 720))
        game.hud.draw(surface, game, (0, 0))
        self.assertEqual(len(game.hud.proficiency_rows), len(PROFICIENCY_CATEGORIES))
        row_rect, category = game.hud.proficiency_rows[0]
        game._on_click(row_rect.center)
        player = game.player
        self.assertEqual(player.weapon_proficiency.get(category), 1)
        self.assertEqual(player.proficiency_points, 1)
        self.assertTrue(game.proficiency_menu)  # one point still unspent
        game.hud.draw(surface, game, (0, 0))
        game._on_click(game.hud.proficiency_close_rect.center)
        self.assertTrue(game.proficiency_menu)
        row_rect, category = game.hud.proficiency_rows[0]
        game._on_click(row_rect.center)
        self.assertFalse(game.proficiency_menu)
        self.assertEqual(player.proficiency_points, 0)

    def test_save_roundtrip_keeps_subclass_proficiency_and_empty_armor(self):
        for subclass in ("gladiator", "kensai"):
            game = headless_game()
            become(game, subclass)
            game.proficiency_menu = False
            game.paused = False
            player = game.player
            if subclass == "kensai":
                player.spend_proficiency_point("large_sword")
                player.proficiency_points = 1
            text = serialize_game(game)
            data = parse_save(text)
            self.assertEqual(data.warnings, [])
            self.assertEqual(data.hero_class, subclass)
            self.assertEqual(data.class_name, player.class_name)
            self.assertEqual(data.equipped_armor, player.armor_key)
            if subclass == "kensai":
                self.assertEqual(data.weapon_proficiency, {"large_sword": 1})
                self.assertEqual(data.proficiency_points, 1)
                self.assertEqual(data.equipped_armor, "")
                self.assertIsNone(data.equipped_helm)
            # Applying the save restores the subclass everywhere at once.
            fresh = Game(seed=11)
            apply_save(fresh, data)
            fresh.proficiency_menu = False
            self.assertEqual(fresh.player.hero_class, subclass)
            self.assertEqual(fresh.player.class_name, player.class_name)
            self.assertEqual(fresh.player.class_title, player.class_title)
            if subclass == "kensai":
                self.assertEqual(fresh.player.ac_eff, 0)
                self.assertEqual(fresh.player.armor_key, "")
                self.assertIsNone(fresh.player.helm_key)
                self.assertIn("kai", fresh.player.abilities)
                self.assertEqual(fresh.player.weapon_proficiency.get("large_sword"), 1)
                self.assertEqual(fresh.player.proficiency_points, 1)
                self.assertGreaterEqual(fresh.player.item_count("cloth"), 1)


if __name__ == "__main__":
    unittest.main()
