"""Lengths in the hand, the way every weapon moves, and the Kensai's groups."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.core.save_txt import load_game_file, save_game
from game.data.items import (PROFICIENCY_HINTS, PROFICIENCY_NAMES, WEAPON_PROFICIENCY, WEAPONS,
                             proficiency_category)
from game.game import Game
from game.render3d import hero_anim, models
from game.render3d.weapon_pose import weapon_family


def span(key):
    heights = [v[2] for v in models.build_weapon_in_hand(key, WEAPONS[key].color).vertices]
    return min(heights), max(heights)


def length(key):
    low, high = span(key)
    return high - low


class TestSizes(unittest.TestCase):
    def test_lengths_stand_in_order(self):
        ladder = ("dagger", "dirk", "worn_shortsword", "shortsword", "ninjato", "sword", "longsword",
                  "bastard_sword", "broadsword", "greatsword")
        lengths = [length(key) for key in ladder]
        self.assertEqual(lengths, sorted(lengths))
        self.assertLess(length("shortbow"), length("bow"))
        self.assertLess(length("bow"), length("longbow"))
        self.assertLess(length("light_crossbow"), length("crossbow"))
        self.assertLess(length("crossbow"), length("heavy_crossbow"))
        self.assertLess(length("battle_axe"), length("greataxe"))
        for short, long in (("javelin", "spear"), ("spear", "glaive"), ("hand_axe", "battle_axe"),
                            ("light_hammer", "war_hammer")):
            self.assertLess(length(short), length(long), (short, long))

    def test_katana_and_wakizashi(self):
        self.assertAlmostEqual(length("katana") / length("wakizashi"), 100 / 62, delta=0.10)
        self.assertGreater(length("katana"), 1.4 * 0.53)        # what it used to be
        self.assertGreaterEqual(length("katana"), length("longsword"))

    def test_hilts_keep_their_shape(self):
        for key in ("katana", "rapier", "longsword", "greatsword"):
            low, high = span(key)
            self.assertLess(-low, 0.30 * (high - low), key)
            self.assertGreater(-low, 0.05, key)


class TestMoves(unittest.TestCase):
    @staticmethod
    def points_at_target(move):
        """Leaning far forward both at the draw and at the blow: a thrust."""
        return move.wind is not None and move.wind[2] > 1.2 and move.hit[2] > 1.2 and abs(move.hit[1]) < 0.3

    def moves(self, key):
        return [hero_anim.blow(weapon_family(key), n, key) for n in range(6)]

    def test_points_thrust_and_edges_cut(self):
        for key in ("rapier", "sai", "dirk"):
            self.assertTrue(all(map(self.points_at_target, self.moves(key))), key)
        for key in ("katana", "wakizashi", "scimitar", "sickle"):
            self.assertFalse(any(map(self.points_at_target, self.moves(key))), key)
            for move in self.moves(key):
                if move.wind is not None and key != "sickle":
                    self.assertGreater(abs(move.wind[1] - move.hit[1]) + abs(move.wind[0] - move.hit[0]), 0.9, key)
        self.assertIn("vágópenge", WEAPONS["wakizashi"].description)

    def test_two_handed_weapons_bring_two_handed_keys(self):
        from game.data.items import weapon_is_two_handed
        for key, series in hero_anim._BY_WEAPON.items():
            self.assertIn(key, WEAPONS)
            for move in series:
                if weapon_is_two_handed(key):
                    self.assertIsNone(move.wind, key)
                elif move.wind is not None:
                    self.assertIsNone(move.both_wind, key)

    def test_series_go_round_and_abilities_win(self):
        self.assertIs(hero_anim.blow("sword", 0, "katana"), hero_anim.blow("sword", 3, "katana"))
        self.assertIsNot(hero_anim.blow("sword", 0, "katana"), hero_anim.blow("sword", 1, "katana"))
        self.assertIs(hero_anim.move_for("cleave", "sword", 1, "katana"), hero_anim.MOVES["cleave"])


class TestGroups(unittest.TestCase):
    def test_the_eight_groups(self):
        self.assertEqual(set(PROFICIENCY_NAMES), {"large_sword", "small_sword", "axe", "blunt", "spiked",
                                                  "spear", "bow", "missile"})
        self.assertEqual(set(PROFICIENCY_HINTS), set(PROFICIENCY_NAMES))
        self.assertLessEqual(set(WEAPONS), set(WEAPON_PROFICIENCY))
        # As the original game sorts them.
        for key, group in {"longsword": "large_sword", "bastard_sword": "large_sword", "greatsword": "large_sword",
                           "scimitar": "large_sword", "shortsword": "small_sword", "dagger": "small_sword",
                           "throwing_knife": "small_sword", "spear": "spear", "glaive": "spear", "club": "blunt",
                           "mace": "blunt", "war_hammer": "blunt", "quarterstaff": "blunt", "flail": "spiked",
                           "morning_star": "spiked", "battle_axe": "axe", "tomahawk": "axe", "longbow": "bow",
                           "sling": "missile", "dart": "missile", "crossbow": "missile",
                           "katana": "large_sword", "wakizashi": "small_sword", None: "blunt"}.items():
            self.assertEqual(proficiency_category(key and f"{key}+2"), group, key)

    def test_old_points_are_given_back(self):
        game = Game(seed=3)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=3)
        hero = game.player
        hero.become_subclass("kensai")
        for old, groups, free in (({"kensai_main": 2, "kensai_heavy": 3}, {}, 1 + 5),
                                  ({"dagger": 2, "polearm": 1, "nonsense": 4}, {"small_sword": 2, "spear": 1}, 1),
                                  ({"large_sword": 5, "missile": 1}, {"large_sword": 5, "missile": 1}, 1)):
            hero.proficiency_points, hero.weapon_proficiency = 1, dict(old)
            path = save_game(game, 1, Path(tempfile.mkdtemp()))
            fresh = Game(seed=1)
            self.addCleanup(fresh.audio.shutdown)
            load_game_file(fresh, path)
            self.assertEqual((fresh.player.weapon_proficiency, fresh.player.proficiency_points), (groups, free))

    def test_the_window_holds_all_eight(self):
        game = Game(seed=3)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=3)
        game.transition = game.popup = None
        hero = game.player
        hero.become_subclass("kensai")
        hero.proficiency_points = 2
        game._open_proficiency_menu()
        game.draw()
        rows = game.hud.proficiency_rows[-8:]
        self.assertEqual([key for _rect, key in rows], list(PROFICIENCY_NAMES))
        for rect, _key in rows:
            self.assertFalse(rect.colliderect(game.hud.proficiency_close_rect))
        from game.ui import theme
        for hint in PROFICIENCY_HINTS.values():
            self.assertLess(theme.text_width(hint, 10), rows[0][0].width - 16, hint)
        if os.environ.get("SHOT"):
            pygame.image.save(game.canvas, os.environ["SHOT"])


class TestBackpackFigure(unittest.TestCase):
    """The figure of the inventory is the hero of the game, weapon in hand."""

    def pieces(self, key, **worn):
        from game.render3d.preview import figure_pieces
        gear = {"armor_key": "chain", "shield_key": None, "helm_key": None, **worn}
        return figure_pieces("player_harcos", (150, 132, 108), (120, 40, 36), key, (200, 200, 210), **gear)

    def test_every_weapon_sits_in_the_palm(self):
        import numpy as np
        from game.render3d import renderer3d as rig
        from game.render3d.weapon_pose import weapon_family
        for key in WEAPONS:
            pieces = self.pieces(key)
            if weapon_family(key) == "whip":
                self.assertGreater(len(pieces), 10)
                continue
            self.assertEqual(len(pieces), 7, key)       # torso, head, legs, arms, weapon
            arm = pieces[5][0][0]
            second = rig.two_handed_grip_delta(key)
            palm = (rig.two_handed_weapon_pose(key, second, 0.0) if second is not None
                    else rig.one_handed_weapon_pose(key))[1]
            self.assertLess(np.linalg.norm(arm - palm, axis=1).min(), 0.09, key)
            self.assertLess(np.linalg.norm(pieces[6][0][0] - palm, axis=1).min(), 0.16, key)
            if second is not None:                      # and the left hand holds on, too
                weapon = pieces[6][0][0]
                left = pieces[4][0][0]
                gap = np.linalg.norm(weapon[:, None] - left[None], axis=2).min()
                self.assertLess(gap, 0.12, key)

    def test_the_same_meshes_as_in_the_dungeon(self):
        parts = models.build_player_parts("player_harcos", (150, 132, 108), (120, 40, 36), "chain", "kite", "steel_cap")
        pieces = self.pieces("katana", shield_key="kite", helm_key="steel_cap")
        for piece, name in zip(pieces, ("torso", "head", "leg_l", "leg_r", "arm_l", "arm_r")):
            self.assertEqual(len(piece[0][0]), len(parts[name][0].vertices), name)
        self.assertEqual(len(pieces[6][0][0]), len(models.build_weapon_in_hand("katana", (200, 200, 210)).vertices))

    def test_it_stays_inside_its_frame(self):
        from game.core.player import Player
        from game.render3d.preview import draw_character_preview
        for key in ("greatsword", "glaive", "spear", "longbow", ""):
            hero = Player(0, 0, "harcos")
            hero.weapon_key = key
            for yaw in (0.0, 0.42, 3.1):
                sheet = pygame.Surface((200, 264), pygame.SRCALPHA)
                draw_character_preview(sheet, sheet.get_rect(), hero, yaw, close=True)
                box = sheet.get_bounding_rect(min_alpha=120)
                self.assertGreaterEqual(box.top, 1, (key, yaw))
                self.assertGreater(box.height, 170, (key, yaw))


if __name__ == "__main__":
    unittest.main()
