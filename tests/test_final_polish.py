"""Regression tests for the final polishing pass.

Covers readable damage/protection bands, the +20 upgrade ceiling, the
upgraded shield AC, real free/follow camera movement, project-local saves,
automatic chest opening and the elite reward.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.dice_and_rules import Dice  # noqa: E402
from game.core.save_txt import save_game  # noqa: E402
from game.core.world import Chest  # noqa: E402
from game.data.bestiary import TEMPLATES, make_monster  # noqa: E402
from game.data.items import (ARMORS, GEAR_SYNERGIES, MAX_UPGRADE, SHIELDS,  # noqa: E402
                             WEAPONS, damage_range_text, find_item,
                             gear_bonuses, protection_text, split_upgrade,
                             upgraded_key)
from game.game import Game  # noqa: E402
from game.paths import save_dir  # noqa: E402
from game.render3d.camera import Camera3D  # noqa: E402


class TestReadableNumbers(unittest.TestCase):
    def test_damage_band_is_written_as_a_range(self):
        self.assertEqual(damage_range_text(Dice(1, 8, 1)), "Sebzés: 2–9")
        self.assertEqual(damage_range_text(Dice(2, 6, 0), upgrade=2), "Sebzés: 4–14")

    def test_protection_text_matches_the_ac_value(self):
        self.assertIn("Védelem: 2", protection_text(-2))
        self.assertIn("Védelem: 4", protection_text(-2, upgrade=2))


class TestUpgradeCeiling(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=21)
        self.game.start_new_game("harcos", seed=21)
        self.player = self.game.player

    def test_weapon_and_armour_stop_at_plus_twenty(self):
        self.player.add_item(upgraded_key("sword", MAX_UPGRADE), 1)
        key = upgraded_key("sword", MAX_UPGRADE)
        self.assertEqual(self.player.upgrade_weapon(key), MAX_UPGRADE)
        self.assertEqual(self.player.weapon_upgrade(key), MAX_UPGRADE)

        self.player.add_item(upgraded_key("plate", MAX_UPGRADE), 1)
        armour_key = upgraded_key("plate", MAX_UPGRADE)
        self.assertEqual(self.player.upgrade_armor(armour_key), MAX_UPGRADE)
        self.assertEqual(split_upgrade(armour_key)[1], MAX_UPGRADE)

    def test_scroll_is_not_consumed_at_the_cap(self):
        self.player.add_item("upgrade_scroll", 1)
        key = upgraded_key("sword", MAX_UPGRADE)
        self.player.add_item(key, 1)
        self.game._apply_upgrade(("weapon", key))
        self.assertEqual(self.player.item_count("upgrade_scroll"), 1)
        self.assertEqual(self.player.weapon_upgrade(key), MAX_UPGRADE)

    def test_upgraded_shield_adds_ac(self):
        self.player.add_item(upgraded_key("buckler", 2), 1)
        self.player.equip(upgraded_key("buckler", 2))
        self.assertEqual(self.player.shield_ac_mod(), -3)
        self.assertEqual(self.player.ac_parts()["shield"], -3)


class TestGearSynergies(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=22)
        self.game.start_new_game("harcos", seed=22)
        self.player = self.game.player
        # The warrior no longer starts with a shield: equip the tested kit.
        self.player.add_item("sword", 1)
        self.player.equip("sword")
        self.player.add_item("buckler", 1)
        self.player.equip("buckler")

    def test_sword_and_shield_synergy_changes_the_real_ac(self):
        self.assertIn("Pajzsfal", [rule.name for rule in self.player.gear_synergies()])
        self.assertEqual(self.player.ac_parts()["gear"], -1)
        before = self.player.ac_eff
        self.player.shield_key = None
        self.assertEqual(self.player.gear_bonus_total("ac"), 0)
        # Both the buckler and the Pajzsfal bonus are lost.
        self.assertEqual(self.player.ac_eff, before + 2)

    def test_upgraded_piece_keeps_its_synergy(self):
        self.player.add_item(upgraded_key("sword", 3), 1)
        self.player.equip(upgraded_key("sword", 3))
        self.player.add_item(upgraded_key("buckler", 2), 1)
        self.player.equip(upgraded_key("buckler", 2))
        self.assertIn("Pajzsfal", [rule.name for rule in self.player.gear_synergies()])
        self.assertEqual(self.player.ac_parts()["gear"], -1)

    def test_two_handed_bonus_reaches_damage_bonus(self):
        before = self.player.damage_bonus()
        self.player.stow_shield()
        self.player.add_item("greatsword", 1)
        self.player.equip("greatsword")
        self.assertIn("Kétkezes súly", [rule.name for rule in self.player.gear_synergies()])
        self.assertEqual(self.player.damage_bonus(), before + 2)

    def test_ranged_bonus_reaches_hit_mods(self):
        self.player.stow_shield()
        self.player.add_item("bow", 1)
        self.player.add_item("leather", 1)
        self.player.equip("bow")
        self.player.equip("leather")
        self.assertIn("Vadász összhang", [rule.name for rule in self.player.gear_synergies()])
        self.assertEqual(self.player.gear_bonus_total("hit"), 2)
        expected = (self.player.weapon.hit_bonus
                    + self.player.weapon_upgrade()
                    + self.player.weapon_strength_penalty()
                    + 2)
        self.assertEqual(self.player.hit_mods()[2], expected)

    def test_two_handed_and_shield_are_mutually_exclusive(self):
        self.player.add_item("greatsword", 1)
        # A clean shield steps aside by itself: the grip never stays blocked.
        self.assertTrue(self.player.equip("greatsword"))
        self.assertTrue(self.player.two_handed)
        self.assertIsNone(self.player.shield_key)
        self.assertIn("pajzs", self.player.last_equip_note.lower())
        # And a shield cannot be taken up while the greatsword is held.
        self.player.add_item("buckler", 1)
        self.assertEqual(self.player.equip("buckler"), "")
        self.assertIn("kétkezes", self.player.last_equip_error.lower())

    def test_two_handed_weapon_stows_the_shield(self):
        # The starting sword and buckler do count, so the stow is a real change.
        self.assertEqual(self.player.ac_parts()["shield"], -1)
        self.player.stow_shield()
        self.player.add_item("greatsword", 1)
        self.player.equip("greatsword")
        self.assertTrue(self.player.two_handed)
        self.assertIsNone(self.player.active_shield_key)
        self.assertIsNone(self.player.shield)
        self.assertEqual(self.player.shield_ac_mod(), 0)
        parts = self.player.ac_parts()
        self.assertEqual(parts["shield"], 0)
        self.assertEqual(parts["gear"], 0)
        names = [rule.name for rule in self.player.gear_synergies()]
        self.assertNotIn("Pajzsfal", names)
        self.assertIn("Kétkezes súly", names)
        # The shield stays equipped: swapping back brings its AC and rule back.
        self.player.equip("sword")
        self.assertFalse(self.player.two_handed)
        self.player.equip("buckler")
        self.assertEqual(self.player.ac_parts()["shield"], -1)
        self.assertEqual(self.player.ac_parts()["gear"], -1)

    def test_two_handed_weapon_takes_the_shield_off_the_model(self):
        from game.render3d.models import (build_player_geared, build_player_parts,
                                          model_for_entity)

        shielded = build_player_parts(self.player.sprite, self.player.color,
                                      self.player.accent_color,
                                      self.player.armor_key, "buckler")
        self.player.stow_shield()
        self.player.add_item("greatsword", 1)
        self.player.equip("greatsword")
        stowed = build_player_parts(self.player.sprite, self.player.color,
                                    self.player.accent_color,
                                    self.player.armor_key,
                                    self.player.active_shield_key)
        self.assertLess(len(stowed["arm_l"][0].vertices),
                        len(shielded["arm_l"][0].vertices))
        mesh, _scale = model_for_entity(self.player)
        bare = build_player_geared(self.player.sprite, self.player.color,
                                   self.player.accent_color,
                                   self.player.armor_key, None,
                                   self.player.helm_key)
        self.assertEqual(mesh.vertices, bare.vertices)

    def test_empty_kit_has_no_rules(self):
        self.assertEqual(gear_bonuses(None, None, None), [])

    def test_every_gear_rule_names_a_real_item(self):
        known = set(WEAPONS) | set(ARMORS) | set(SHIELDS)
        for rule in GEAR_SYNERGIES:
            self.assertLessEqual(rule.weapons | rule.armors | rule.shields,
                                 known, rule.name)


class TestEliteRewards(unittest.TestCase):
    def test_elite_is_stronger_and_leaves_more_loot(self):
        plain = make_monster("goblin", 100, 100, 4)
        elite = make_monster("goblin", 100, 100, 4, elite=True)
        self.assertFalse(plain.elite)
        self.assertTrue(elite.elite)
        self.assertTrue(elite.name.startswith("Elit "))
        self.assertGreater(elite.max_hp, plain.max_hp)
        self.assertEqual(elite.xp, plain.xp)
        self.assertEqual(elite.gold, int(plain.gold * 1.8) + 5)
        self.assertEqual(elite.loot.count("heal_potion"), 1)
        self.assertEqual(elite.ac, plain.ac - 1)
        self.assertEqual(elite.thac0, plain.thac0 - 1)
        self.assertEqual(elite.attack.hit_bonus, plain.attack.hit_bonus + 1)
        self.assertNotEqual(elite.color, plain.color)

    def test_every_monster_loot_key_is_a_real_item(self):
        for key, template in TEMPLATES.items():
            for item in template.loot:
                find_item(item)
            for item in make_monster(key, 0, 0, 12, elite=True).loot:
                find_item(item)

    def test_elite_death_actually_pays_the_purse_and_drops_the_draught(self):
        game = Game(seed=24)
        game.start_new_game("harcos", seed=24)
        elite = make_monster("goblin", game.player.x, game.player.y, 4, elite=True)
        game.level.entities.append(elite)
        gold_before = game.player.gold
        heals_before = sum(1 for item in game.level.items if item.key == "heal_potion")
        game.engine._on_death(elite, game.player)
        self.assertEqual(game.player.gold, gold_before + elite.gold)
        self.assertGreater(sum(1 for item in game.level.items if item.key == "heal_potion"),
                           heals_before)


class TestSavesFolder(unittest.TestCase):
    def test_saves_folder_is_next_to_the_game(self):
        path = save_dir()
        self.assertEqual(path.name, "saves")
        self.assertTrue(path.is_dir())

    def test_save_actually_writes_the_slot_in_the_given_folder(self):
        game = Game(seed=23)
        game.start_new_game("harcos", seed=23)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(game, 2, Path(tmp))
            self.assertTrue(path.is_file())
            self.assertEqual(path.name, "slot2.sav")
            self.assertEqual(path.parent, Path(tmp))
            # Sealed container: the seal is visible, the game state is not.
            text = path.read_text(encoding="utf-8")
            self.assertIn("SBDSAV=2", text)
            self.assertNotIn("CLASS=harcos", text)


class TestAutoChest(unittest.TestCase):
    def test_stepping_in_front_of_a_chest_opens_it_and_names_the_loot(self):
        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        before = game.player.item_count("greater_heal")
        chest = Chest(x=game.player.x + TILE, y=game.player.y,
                      loot=["greater_heal"], gold=17, generated=True)
        game.level.chests.append(chest)
        game._auto_open_chests()
        self.assertTrue(chest.opened)
        self.assertGreater(game.player.item_count("greater_heal"), before)
        log = " ".join(entry.text for entry in game.log.entries)
        self.assertIn("Nagy gyógyital", log)
        self.assertIn("17 arany", log)


class TestCameraModes(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=8)
        self.game.start_new_game("harcos", seed=8)
        self.camera = self.game.renderer.camera
        self.game.camera_mode = "follow"

    def _toggle(self):
        """Toggle camera mode without writing the developer's real settings."""
        with patch.object(self.game, "persist_settings"):
            self.game._menu_action("camera_toggle")
            if self.game.camera_mode == "first":     # his own eyes come in between
                self.game._menu_action("camera_toggle")

    def test_pitch_changes_height_and_is_clamped(self):
        self.camera.snap_to(5, 5)
        self.camera.set_pitch(20)
        low = self.camera.height
        self.camera.set_pitch(70)
        high = self.camera.height
        self.assertGreater(high, low)
        self.camera.set_pitch(5)
        self.assertEqual(self.camera.pitch_deg, 20.0)
        self.camera.set_pitch(90)
        self.assertEqual(self.camera.pitch_deg, 70.0)

    def test_free_camera_is_not_recentred_by_update_or_draw(self):
        self._toggle()
        self.assertEqual(self.game.camera_mode, "free")
        self.assertEqual(self.camera.mode, "free")
        self.camera.pan(2.0, 1.0)
        target = tuple(self.camera.target)
        self.game.draw()
        self.assertAlmostEqual(self.camera.target[0], target[0], places=3)
        self.assertAlmostEqual(self.camera.target[1], target[1], places=3)
        self.game.player.x += TILE * 2
        self.game.update(1 / 60)
        self.assertAlmostEqual(self.camera.target[0], target[0], places=3)
        self.assertAlmostEqual(self.camera.target[1], target[1], places=3)

    def test_follow_mode_glides_back_to_the_hero(self):
        # A creature nearby would draw the camera a little towards itself.
        self.game.level.entities = [self.game.player]
        self._toggle()
        self.camera.pan(3.0, 2.0)
        free_target = tuple(self.camera.target)
        self._toggle()
        self.assertEqual(self.game.camera_mode, "follow")
        # The switch keeps the render position: no jump back to the hero.
        self.assertAlmostEqual(self.camera.target[0], free_target[0], places=3)
        self.assertAlmostEqual(self.camera.target[1], free_target[1], places=3)
        for _ in range(120):
            self.game.update(1 / 60)
        self.assertAlmostEqual(self.camera.target[0], self.game.player.x / TILE, places=2)
        self.assertAlmostEqual(self.camera.target[1], self.game.player.y / TILE, places=2)
        self.game.player.y += TILE
        for _ in range(120):
            self.game.update(1 / 60)
        self.assertAlmostEqual(self.camera.target[1], self.game.player.y / TILE, places=2)

    def test_free_camera_clamps_to_the_map_without_resetting_pan(self):
        self._toggle()
        self.camera.pan(-999.0, -999.0)
        self.game._sync_camera(0.0)
        self.assertEqual(self.camera.target, [0.5, 0.5])

    def test_camera_mode_has_one_source_of_truth(self):
        self.game.camera_mode = "free"
        self.assertEqual(self.camera.mode, "free")
        self.game.camera_mode = "follow"
        self.assertEqual(self.camera.mode, "follow")


class TestInGameKeybinds(unittest.TestCase):
    def test_game_menu_opens_the_remap_overlay_and_captures_a_key(self):
        game = Game(seed=9)
        game.start_new_game("harcos", seed=9)
        game._menu_action("keybinds")
        self.assertTrue(game.show_keys)
        game._capture_action = "pause"
        # Keep the capture from changing the shared test settings for later tests.
        with patch.object(game, "persist_settings"):
            game._on_key(pygame.K_p)
        self.assertEqual(game.keybinds.key("pause"), pygame.K_p)
        self.assertIsNone(game._capture_action)

    def test_focus_loss_clears_drag_and_movement(self):
        game = Game(seed=9)
        game.start_new_game("harcos", seed=9)
        game._drag = {"button": 3, "pos": (10, 10), "origin": (10, 10),
                      "distance": 0.0, "pan": True}
        game.player.moving = True
        pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        game.handle_events()
        self.assertFalse(game._window_focused)
        self.assertIsNone(game._drag)
        self.assertFalse(game.player.moving)


if __name__ == "__main__":
    unittest.main()
