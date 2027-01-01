"""Checks for the interactive regional sign system.

Covers the 5 x 15 tip data, regional styling, sign placement in every region,
click-only activation (the old walk-up trigger is gone), the board and its
neighbour tiles as the hit zone, the fog-of-war guard, the permanent tip of a
sign, the fly-like star swarm (10-30 stars inside +-0.5 tile), the
instant removal of every star on the click, and the X/Esc closes.
"""

from __future__ import annotations

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import LOGICAL_H, LOGICAL_W, TILE  # noqa: E402
from game.core.world import FLOOR  # noqa: E402
from game.data import sign_tips  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import meshy_signs, regional_assets as RA  # noqa: E402
from game.render3d.decor_placement import plan_regional_signs  # noqa: E402
from game.ui import sign_popup as SP  # noqa: E402
from game.ui import theme as T  # noqa: E402
from game.ui.sign_popup import SignPopup, sign_screen_point, star_offset  # noqa: E402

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
        game.renderer.camera.behind = False     # every neighbour tile in the picture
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

    def test_walking_to_a_sign_never_opens_the_panel(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                for _ in range(4):
                    game.update(0.05)
                self.assertFalse(game.sign_popup.is_open)
                self.assertFalse(game.modal_active())
                # The unread sign carries its star swarm in the world view.
                game.draw()
                count = game.sign_popup.star_count_for(sign)
                self.assertGreaterEqual(count, SignPopup.STAR_MIN_COUNT)
                self.assertLessEqual(count, SignPopup.STAR_MAX_COUNT)
                self.assertTrue(game.sign_popup.stars_alive)

    def test_neighbour_tile_click_opens_and_all_stars_vanish_at_once(self):
        game = self.game
        game.load_floor(6)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        self.assertGreaterEqual(game.sign_popup.star_count_for(sign), 10)
        self.assertGreater(game.sign_popup.active_star_count(), 0)
        # Click a tile right next to the sign (the tile it faces).
        fx = sign["tx"] + sign["ox"]
        fy = sign["ty"] + sign["oy"]
        point = SP._tile_screen_point(game.renderer.camera,
                                      fx + 0.5, fy + 0.5, 0.05)
        self.assertIsNotNone(point)
        self.assertIs(game._sign_at(point), sign)
        game._on_click(point, 1)
        self.assertTrue(game.sign_popup.is_open)
        self.assertEqual(game.sign_popup.region, "prison")
        self.assertIn(game.sign_popup._tip_text, sign_tips.SIGN_TIPS["prison"])
        # Instant: no star slot stays active for this sign, no fade runs.
        self.assertFalse(game.sign_popup.stars_alive)
        self.assertEqual(game.sign_popup.active_star_count(), 0)
        self.assertEqual(game.sign_popup.star_count_for(sign), 0)
        self.assertNotIn((sign["tx"], sign["ty"]), game.sign_popup._swarms)
        self.assertIsNone(game.path_target)
        self.assertTrue(game.modal_active())
        # The hero is frozen behind the panel.
        frozen_at = game.elapsed
        game.update(0.05)
        self.assertEqual(game.elapsed, frozen_at)
        opened_text = game.sign_popup._tip_text
        # X closes the panel at once and gives the input back.
        game.draw()
        game._on_click(game.sign_popup.CLOSE_RECT.center, 1)
        self.assertFalse(game.sign_popup.is_open)
        self.assertFalse(game.modal_active())
        self.assertIsNone(game.sign_popup.sign)
        game.update(0.05)
        game.draw()
        self.assertFalse(game.sign_popup.stars_alive)
        self.assertEqual(game.sign_popup.star_count_for(sign), 0)
        # A second click shows the very same advice and spawns no stars.
        game._on_click(point, 1)
        self.assertTrue(game.sign_popup.is_open)
        self.assertEqual(game.sign_popup._tip_text, opened_text)
        game.update(0.05)
        self.assertFalse(game.sign_popup.stars_alive)
        # Esc closes and returns input; Esc is the game menu again.
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.sign_popup.is_open)
        self.assertFalse(game.modal_active())
        game._on_key(pygame.K_ESCAPE)
        self.assertTrue(game.show_menu)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.show_menu)

    def test_board_click_and_untouched_sign_keeps_its_stars(self):
        game = self.game
        # Any floor will do where one board can be read from another.
        for floor in (f for f in range(1, 25) if f % 5):
            game.load_floor(floor)
            signs = game.level.signs
            for sign in signs:
                game.level.update_fov(sign["ax"] * TILE, sign["ay"] * TILE, force=True)
                if any(other is not sign and game.level.is_visible_px(
                        other["ax"] * TILE, other["ay"] * TILE) for other in signs):
                    break
            else:
                continue
            break
        else:
            self.fail("no two boards in sight of each other")
        self._enter_sign_tile(game, sign)
        point = sign_screen_point(game.renderer.camera, sign, 0.52)
        self.assertIsNotNone(point)
        game._on_click(point, 1)
        self.assertTrue(game.sign_popup.is_open)
        # The clicked sign is read: its own swarm vanishes at once.
        clicked = (sign["tx"], sign["ty"])
        self.assertNotIn(clicked, game.sign_popup._swarms)
        self.assertEqual(game.sign_popup.star_count_for(sign), 0)
        # An untouched unread sign that is still in view keeps its stars.
        others = [s for s in signs
                  if (s["tx"], s["ty"]) != clicked
                  and game.level.is_visible_px(s["ax"] * TILE,
                                               s["ay"] * TILE)]
        self.assertTrue(others, "another unread sign should be in sight")
        for other in others:
            self.assertGreaterEqual(
                game.sign_popup.star_count_for(other),
                SignPopup.STAR_MIN_COUNT)
        self.assertTrue(game.sign_popup.stars_alive)
        self.assertGreater(game.sign_popup.active_star_count(), 0)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.sign_popup.is_open)

    def test_unseen_sign_is_not_clickable(self):
        game = self.game
        game.load_floor(1)
        sign = game.level.signs[0]
        # Stand far away from the sign so it stays outside the FOV.
        spot = None
        for ty in range(game.level.h):
            for tx in range(game.level.w):
                if game.level.tile(tx, ty) != FLOOR:
                    continue
                if abs(tx - sign["tx"]) + abs(ty - sign["ty"]) < 14:
                    continue
                if (tx, ty) in game.level.vegetation_blocks:
                    continue
                spot = (tx, ty)
                break
            if spot is not None:
                break
        self.assertIsNotNone(spot)
        game.player.x = (spot[0] + 0.5) * TILE
        game.player.y = (spot[1] + 0.5) * TILE
        game.level.update_fov(game.player.x, game.player.y, force=True)
        game.renderer.focus(game.player)
        self.assertFalse(game.level.is_visible_px(sign["ax"] * TILE,
                                                  sign["ay"] * TILE))
        point = sign_screen_point(game.renderer.camera, sign, 0.52)
        if point is not None:
            self.assertIsNone(game._sign_at(point))
            game._on_click(point, 1)
            self.assertFalse(game.sign_popup.is_open)
        game.draw()
        self.assertEqual(game.sign_popup.star_count_for(sign), 0)
        self.assertFalse(game.sign_popup.stars_alive)

    def test_tip_is_permanent_in_every_region(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                point = sign_screen_point(game.renderer.camera, sign, 0.52)
                self.assertIsNotNone(point)
                game._on_click(point, 1)
                self.assertTrue(game.sign_popup.is_open)
                first_text = game.sign_popup._tip_text
                self.assertIn(first_text, sign_tips.SIGN_TIPS[region])
                game.sign_popup.close()
                for _ in range(3):
                    game._on_click(point, 1)
                    self.assertTrue(game.sign_popup.is_open)
                    self.assertEqual(game.sign_popup._tip_text, first_text)
                    game._on_key(pygame.K_ESCAPE)
                game.draw()
                self.assertEqual(game.sign_popup.star_count_for(sign), 0)
                self.assertNotIn((sign["tx"], sign["ty"]), game.sign_popup._swarms)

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
                    popup.open(fresh, game.level.zone.key)
                    self.assertEqual(popup._tip_text, kept_text)
                    popup.close()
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

    def test_star_swarm_is_fly_like_and_stays_within_half_a_tile(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                game.draw()
                stars = game.sign_popup.stars_for_sign(sign)
                self.assertGreaterEqual(len(stars), 10)
                self.assertLessEqual(len(stars), 30)
                wobbling = 0
                for star in stars:
                    radii = []
                    angles = []
                    for step in range(12):
                        t = step * 0.17
                        ox, oy, z = star_offset(star, t)
                        self.assertLessEqual(abs(ox), 0.5 + 1e-9)
                        self.assertLessEqual(abs(oy), 0.5 + 1e-9)
                        self.assertGreater(z, 0.05)
                        self.assertLess(z, 0.95)
                        radii.append(math.hypot(ox, oy))
                        angles.append(math.atan2(oy, ox))
                    if max(radii) - min(radii) > 0.02:
                        wobbling += 1
                # Not a rigid circle: most stars breathe in and out.
                self.assertGreater(wobbling, len(stars) // 2)

    def test_star_swarm_follows_the_sign_and_animates(self):
        game = self.game
        game.load_floor(11)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        game.draw()
        slot = game.sign_popup._swarms[(sign["tx"], sign["ty"])]
        stars_before = slot["stars"]
        for _ in range(5):
            game.update(0.03)
            game.draw()
        self.assertIs(game.sign_popup._swarms[(sign["tx"], sign["ty"])], slot)
        self.assertIs(slot["stars"], stars_before)
        self.assertGreater(game.sign_popup._clock, 0.0)

    def test_read_sign_stars_vanish_and_new_floor_gets_fresh_swarms(self):
        game = self.game
        game.load_floor(1)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        game.draw()
        popup = game.sign_popup
        key = (sign["tx"], sign["ty"])
        slot = popup._swarms[key]
        point = sign_screen_point(game.renderer.camera, sign, 0.52)
        game._on_click(point, 1)
        self.assertNotIn(key, popup._swarms)
        self.assertIs(slot["sign"], sign)
        self.assertEqual(popup.star_count_for(sign), 0)
        self.assertEqual(popup.stars_for_sign(sign), ())
        game._on_key(pygame.K_ESCAPE)
        # A new floor creates fresh swarms for its own unread signs.
        game.load_floor(6)
        sign2 = game.level.signs[0]
        self._enter_sign_tile(game, sign2)
        slot2 = popup._swarms[(sign2["tx"], sign2["ty"])]
        self.assertTrue(slot2["active"])
        self.assertGreaterEqual(slot2["count"], 10)

    def test_panel_is_centred_styled_large_and_cached(self):
        game = self.game
        game.load_floor(11)
        sign = game.level.signs[0]
        self._enter_sign_tile(game, sign)
        point = sign_screen_point(game.renderer.camera, sign, 0.52)
        game._on_click(point, 1)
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
        # Yellow star sprites exist and are cached.
        self.assertGreater(len(SP._STAR_SPRITES), 0)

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

    def test_styles_cover_every_region_and_bounds(self):
        game = self.game
        for region, floor in REGION_FLOORS:
            with self.subTest(region=region, floor=floor):
                game.load_floor(floor)
                sign = game.level.signs[0]
                self._enter_sign_tile(game, sign)
                point = sign_screen_point(game.renderer.camera, sign, 0.52)
                game._on_click(point, 1)
                self.assertTrue(game.sign_popup.is_open)
                game.draw()
                self.assertIn(region, game.sign_popup._panel_cache)
                game._on_key(pygame.K_ESCAPE)
                self.assertFalse(game.sign_popup.is_open)
                self.assertEqual(game.sign_popup.star_count_for(sign), 0)
                self.assertNotIn((sign["tx"], sign["ty"]), game.sign_popup._swarms)


if __name__ == "__main__":
    unittest.main()
