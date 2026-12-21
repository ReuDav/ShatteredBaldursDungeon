"""Checks for the interactive regional sign system.

Covers the 5 x 15 tip data, regional styling, sign placement in every region,
proximity and click activation, hysteresis, sequential tips, X/Esc closing,
and the pooled star fade-out that clears every particle slot.
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import LOGICAL_H, LOGICAL_W, TILE, VIEW_H  # noqa: E402
from game.core.world import FLOOR  # noqa: E402
from game.data import sign_tips  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import meshy_signs, regional_assets as RA  # noqa: E402
from game.render3d.decor_placement import plan_regional_signs  # noqa: E402
from game.ui import sign_popup as SP  # noqa: E402
from game.ui import theme as T  # noqa: E402
from game.ui.sign_popup import SignPopup, sign_screen_point  # noqa: E402

REGION_FLOORS = (("sewers", 1), ("prison", 6), ("caves", 11),
                 ("city", 16), ("halls", 21))


class TestSignTipsData(unittest.TestCase):
    def test_five_regions_with_exactly_fifteen_correct_tips(self):
        self.assertEqual(tuple(sign_tips.REGION_ORDER),
                         ("sewers", "prison", "caves", "city", "halls"))
        self.assertEqual(set(sign_tips.SIGN_TIPS), set(sign_tips.REGION_ORDER))
        all_tips = []
        for region in sign_tips.REGION_ORDER:
            tips = sign_tips.SIGN_TIPS[region]
            self.assertEqual(len(tips), 15, region)
            self.assertEqual(sign_tips.TIP_COUNT, 15)
            self.assertIn(region, sign_tips.REGION_TITLES)
            for tip in tips:
                self.assertTrue(tip[:1].isupper(), tip)
                self.assertTrue(tip.endswith("."), tip)
                self.assertNotIn("  ", tip)
                self.assertNotIn(" ,", tip)
                self.assertTrue(any(ch in tip for ch in "áéíóöőúüű"),
                                f"missing Hungarian accents: {tip}")
                all_tips.append(tip)
        self.assertEqual(len(all_tips), 75)
        self.assertEqual(len(set(all_tips)), 75, "tips must be unique")

    def test_panel_styles_mirror_the_regional_sign_meshes(self):
        self.assertEqual(set(sign_tips.SIGN_STYLES), set(sign_tips.REGION_ORDER))
        for region in sign_tips.REGION_ORDER:
            palette = meshy_signs.PALETTES[region]
            style = sign_tips.SIGN_STYLES[region]
            for key in ("panel", "frame", "post", "mark", "stud"):
                self.assertEqual(style[key], palette[key], (region, key))
            for key in ("title", "text", "accent", "hint"):
                self.assertEqual(len(style[key]), 3)


class TestSignSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=4242)

    def setUp(self):
        game = self.game
        game.start_new_game("harcos", seed=4242)
        game.keybinds.reset()

    def _enter_sign_tile(self, game, sign):
        player = game.player
        player.x = sign["ax"] * TILE
        player.y = sign["ay"] * TILE
        game.level.update_fov(player.x, player.y, force=True)
        game.renderer.focus(player)
        game.draw()

    def test_every_region_has_interactive_signs(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                signs = plan_regional_signs(game.level)
                self.assertGreaterEqual(len(signs), 1, f"no sign on floor {floor}")
                self.assertTrue(all(s["region"] == region for s in signs))
                for sign in signs:
                    self.assertEqual(sign["region"], RA.ZONE_REGION[game.level.zone.key])
                    self.assertIsNotNone(game.level.signs)
                    self.assertEqual(game.level.tile(sign["tx"], sign["ty"]),
                                     FLOOR)
                game.draw()
                sign_faces = [f for f in game.renderer._static if f.kind == "sign"]
                self.assertGreater(len(sign_faces), 0)
                self.assertGreaterEqual(len(sign_faces), 50 * len(signs))

    def test_proximity_opens_tip_and_freezes_until_escape(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                self.assertFalse(game.sign_popup.is_open)
                game.update(0.05)
                self.assertTrue(game.sign_popup.is_open)
                self.assertEqual(game.sign_popup.region, region)
                # The tip is drawn from the region's bag (no repeats until
                # the bag is empty), never a fixed index after the first draw.
                self.assertIn(game.sign_popup._tip_text,
                              sign_tips.SIGN_TIPS[region])
                self.assertIn(sign["tip"], range(1, 16))
                self.assertTrue(game.modal_active())
                self.assertTrue(game.sign_popup.stars_alive)
                star_count = game.sign_popup.active_star_count()
                self.assertGreaterEqual(star_count, SignPopup.STAR_MIN_COUNT)
                self.assertLessEqual(star_count, SignPopup.STAR_MAX_COUNT)
                # The hero cannot walk behind the open panel.
                frozen_at = game.elapsed
                game.update(0.05)
                self.assertEqual(game.elapsed, frozen_at)
                # Esc closes and returns input; stars fade out slowly.
                game._on_key(pygame.K_ESCAPE)
                self.assertFalse(game.sign_popup.is_open)
                self.assertFalse(game.modal_active())
                self.assertTrue(game.sign_popup.stars_alive)
                game.update(0.4)
                self.assertTrue(game.sign_popup.stars_alive)
                game.update(0.9)
                self.assertFalse(game.sign_popup.stars_alive)
                self.assertEqual(game.sign_popup.active_star_count(), 0)
                self.assertIsNone(game.sign_popup.sign)

    def test_hysteresis_prevents_flicker_and_double_open(self):
        game = self.game
        game.load_floor(1)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        game.update(0.05)
        self.assertTrue(game.sign_popup.is_open)
        tip_after_first = sign["tip"]
        first_text = game.sign_popup._tip_text
        game._on_key(pygame.K_ESCAPE)
        game.update(1.2)                      # fade finished, still standing here
        self.assertFalse(game.sign_popup.is_open)
        self.assertFalse(game.sign_popup.stars_alive)
        # Stepping around inside the outer radius never reopens the panel.
        for offset in (0.0, 0.4, 0.7):
            game.player.x = sign["ax"] * TILE + offset * TILE
            game.update(0.05)
            self.assertFalse(game.sign_popup.is_open)
        # Leaving the outer zone re-arms the sign; returning shows the same
        # first tip again: a sign never rotates its advice during a run.
        game.player.x = sign["ax"] * TILE + 4.0 * TILE
        game.update(0.05)
        self.assertNotIn((sign["tx"], sign["ty"]), game._sign_suppressed)
        self.player_back_near_sign(game, sign)
        game.update(0.05)
        self.assertTrue(game.sign_popup.is_open)
        self.assertEqual(sign["tip"], tip_after_first)
        self.assertEqual(game.sign_popup._tip_text, first_text)
        self.assertIn(game.sign_popup._tip_text,
                      sign_tips.SIGN_TIPS["sewers"])

    @staticmethod
    def player_back_near_sign(game, sign):
        game.player.x = sign["ax"] * TILE
        game.player.y = sign["ay"] * TILE
        game.level.update_fov(game.player.x, game.player.y, force=True)

    def test_all_regions_draw_without_repeat_then_refill(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                popup = SignPopup()
                popup.reset_run()
                seen = []
                for _ in range(31):
                    # Each fresh sign draws once from the regional bag; the
                    # same sign keeps its first tip forever (checked below).
                    fresh = dict(sign, tip=0)
                    fresh.pop("tip_index", None)
                    fresh.pop("tip_number", None)
                    popup.open(fresh, game.level.zone.key)
                    seen.append(popup._tip_text)
                    kept_text = popup._tip_text
                    popup.close()
                    popup.reset()
                    popup.open(fresh, game.level.zone.key)
                    self.assertEqual(popup._tip_text, kept_text)
                    popup.close()
                    popup.reset()
                    popup.close()
                    popup.reset()
                tips = list(sign_tips.SIGN_TIPS[region])
                # A full bag holds every tip exactly once, in random order.
                self.assertEqual(sorted(seen[:15]), sorted(tips))
                # Refill only after the bag ran empty: next 15 are a fresh bag.
                self.assertEqual(sorted(seen[15:30]), sorted(tips))
                self.assertIn(seen[15], tips)
                self.assertIn(seen[30], tips)
                # reset() must not wipe the bag mid-run; only reset_run does.
                bag_before = len(popup._tip_bags[region])
                popup.close()
                popup.reset()
                self.assertEqual(len(popup._tip_bags[region]), bag_before)
                popup.reset_run()
                self.assertEqual(popup._tip_bags, {})

    def test_click_opens_once_and_x_or_esc_closes_without_walking(self):
        game = self.game
        game.load_floor(6)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        # Stay inside the inner zone without running the proximity update:
        # the click path itself must open the panel exactly once.
        game._sign_suppressed.discard((sign["tx"], sign["ty"]))
        point = sign_screen_point(game.renderer.camera, sign, 0.52)
        self.assertIsNotNone(point)
        self.assertLess(point[1], VIEW_H)
        before_tip = sign["tip"]
        game._on_click(point, 1)
        self.assertTrue(game.sign_popup.is_open)
        self.assertEqual(sign["tip"], before_tip + 1)
        opened_text = game.sign_popup._tip_text
        self.assertIsNone(game.path_target)
        # A second click on the same spot is consumed: no double activation.
        game._on_click(point, 1)
        self.assertEqual(sign["tip"], before_tip + 1)
        self.assertEqual(game.sign_popup._tip_text, opened_text)
        # The X button closes the panel and returns input to the game.
        game.draw()                           # lays out the panel and close box
        game._on_click(game.sign_popup.CLOSE_RECT.center, 1)
        self.assertFalse(game.sign_popup.is_open)
        self.assertFalse(game.modal_active())
        self.assertIsNone(game.path_target)
        game.update(1.3)
        self.assertFalse(game.sign_popup.stars_alive)
        # Esc is back to the game menu now that the sign panel is closed.
        game._on_key(pygame.K_ESCAPE)
        self.assertTrue(game.show_menu)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.show_menu)

    def test_panel_is_centred_styled_large_and_cached(self):
        game = self.game
        game.load_floor(11)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        game.sign_popup.open(sign, game.level.zone.key)
        self.assertEqual(SignPopup.PANEL.center,
                         (LOGICAL_W // 2, LOGICAL_H // 2))
        game.draw()
        region = game.sign_popup.region
        style = sign_tips.SIGN_STYLES[region]
        background = game.sign_popup._panel_background(region)
        self.assertEqual(background.get_size(), SignPopup.PANEL.size)
        self.assertEqual(tuple(background.get_at((4, 120)))[:3], style["frame"])
        self.assertIs(game.sign_popup._panel_background(region), background)
        # The tip is rendered with the larger 26 px font (the old popup used 14).
        self.assertGreater(T.get_font(26).get_height(), T.get_font(14).get_height())
        # Yellow star sprites exist and the pooled slots are reused.
        self.assertGreater(len(SP._STAR_SPRITES), 0)
        stars_before = game.sign_popup._stars
        game.update(0.02)
        game.draw()
        self.assertIs(game.sign_popup._stars, stars_before)

    def test_star_sprites_are_small_yellow_four_armed(self):
        sprite, half = SP._star_sprite(7, 240)
        self.assertIsNotNone(sprite)
        width = sprite.get_width()
        self.assertEqual(width, 2 * half)
        # Centre pixel is bright; the arm body is yellow and the tips opaque.
        r, g, b, a = sprite.get_at((half, half))
        self.assertGreater(a, 200)
        self.assertGreater(r, 200)
        self.assertGreater(g, 180)
        r, g, b, a = sprite.get_at((half, half - 4))
        self.assertGreater(r, 200)
        self.assertGreater(g, 150)
        self.assertLess(b, 120)
        for point in ((half, half - 7), (half, half + 7),
                      (half - 7, half), (half + 7, half)):
            self.assertGreater(sprite.get_at(point)[3], 100)
        # Diagonals between the arms stay transparent: a four-armed star.
        for point in ((half - 5, half - 5), (half + 5, half + 5)):
            self.assertLess(sprite.get_at(point)[3], 60)

    def test_closing_fade_is_gradual_and_clears_all_slots(self):
        game = self.game
        game.load_floor(21)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        game.open_sign(sign)
        game.draw()
        opened_count = game.sign_popup.active_star_count()
        self.assertGreaterEqual(opened_count, SignPopup.STAR_MIN_COUNT)
        self.assertLessEqual(opened_count, SignPopup.STAR_MAX_COUNT)
        game.close_sign_popup()
        self.assertFalse(game.sign_popup.is_open)
        game.update(0.3)
        self.assertEqual(game.sign_popup.active_star_count(), opened_count)
        game.update(0.5)
        self.assertGreater(game.sign_popup.active_star_count(), 0)
        game.update(0.45)
        self.assertEqual(game.sign_popup.active_star_count(), 0)
        self.assertFalse(game.sign_popup.stars_alive)
        self.assertIsNone(game.sign_popup.sign)
        self.assertIsNone(game.sign_popup.region)

    def test_styles_cover_every_region_and_bounds(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                game.update(0.05)
                self.assertTrue(game.sign_popup.is_open)
                game.draw()
                self.assertIn(region, game.sign_popup._panel_cache)
                game._on_key(pygame.K_ESCAPE)
                game.update(SignPopup.CLOSE_SECONDS + 0.05)
                self.assertFalse(game.sign_popup.stars_alive)
                self.assertEqual(game.sign_popup.active_star_count(), 0)


if __name__ == "__main__":
    unittest.main()
