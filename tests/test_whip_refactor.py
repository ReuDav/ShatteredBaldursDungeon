"""Tests for the whipped-up whip refactor: variants, LOD, wave animation,
identification-gated blessed/cursed sheen and the refreshed illustrations."""

from __future__ import annotations

import math
import os
import types
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game import whip_settings
from game.data.items import (WEAPONS, dice_range, item_display_name,
                             item_visual, weapon_category)
from game.render3d import whip
from game.render3d.models import build_model
from game.ui.item_illustrations import illustration_path

WHIP_COLOR = tuple(WEAPONS["whip"].color)


def _bounds(mesh):
    xs = [v[0] for v in mesh.vertices]
    ys = [v[1] for v in mesh.vertices]
    zs = [v[2] for v in mesh.vertices]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def _pose(variant, time_value, progress=None):
    chain = whip.get_chain(variant, 0, WHIP_COLOR)
    pose = whip.WhipPose(len(chain.lengths), chain.lengths)
    pose.update(time_value, False, False, progress, variant)
    return pose


class TestWhipVariants(unittest.TestCase):
    def tearDown(self):
        whip_settings.reset_whip_variant()

    def test_three_selectable_variants_share_scale_and_differ_in_shape(self):
        widths = {}
        for letter in whip_settings.VARIANTS:
            whip_settings.set_whip_variant(letter)
            sprite = item_visual("whip")
            self.assertEqual(sprite, f"item_whip_{letter.lower()}")
            mesh = build_model(sprite, WHIP_COLOR)
            self.assertGreaterEqual(len(mesh.faces), 40, letter)
            x0, x1, y0, y1, z0, z1 = _bounds(mesh)
            self.assertAlmostEqual(z0, 0.0, delta=0.03, msg=letter)
            self.assertAlmostEqual(z1, 0.80, delta=0.03, msg=letter)
            widths[letter] = round(x1 - x0, 3)
        # Each variant has its own rest silhouette (width differs noticeably).
        self.assertEqual(len(set(widths.values())), 3, widths)
        ordered = sorted(widths.values())
        self.assertGreater(ordered[1] - ordered[0], 0.02, widths)
        self.assertGreater(ordered[2] - ordered[1], 0.02, widths)

    def test_lod1_is_lighter_but_keeps_pivot_and_height(self):
        for letter in whip_settings.VARIANTS:
            whip_settings.set_whip_variant(letter)
            sprite = item_visual("whip")
            self.assertEqual(whip.lod_sprite(sprite), f"item_whip_{letter.lower()}_lod1")
            lod0 = build_model(sprite, WHIP_COLOR)
            lod1_mesh = build_model(whip.lod_sprite(sprite), WHIP_COLOR)
            self.assertLess(len(lod1_mesh.faces), len(lod0.faces), letter)
            _x0, _x1, _y0, _y1, z0, z1 = _bounds(lod1_mesh)
            self.assertAlmostEqual(z0, 0.0, delta=0.03, msg=letter)
            self.assertAlmostEqual(z1, 0.80, delta=0.03, msg=letter)

    def test_lod_sprite_only_maps_whip_variants(self):
        self.assertEqual(whip.lod_sprite("item_whip_b"), "item_whip_b_lod1")
        self.assertIsNone(whip.lod_sprite("sword"))
        self.assertIsNone(whip.lod_sprite("item_whip_a_lod1"))

    def test_legacy_sprite_alias_and_cycle(self):
        self.assertEqual(len(build_model("item_whip", WHIP_COLOR).faces),
                         len(build_model("item_whip_a", WHIP_COLOR).faces))
        whip_settings.reset_whip_variant()
        first = whip_settings.whip_variant()
        seen = [first]
        for _ in range(len(whip_settings.VARIANTS)):
            seen.append(whip_settings.cycle_whip_variant())
        self.assertEqual(seen[0], seen[-1])
        self.assertEqual(set(seen[:-1]), set(whip_settings.VARIANTS))
        for letter in whip_settings.VARIANTS:
            whip_settings.set_whip_variant(letter)
            self.assertEqual(item_visual("whip+2", None),
                             f"item_whip_{letter.lower()}")

    def test_illustrations_follow_variant(self):
        for letter in whip_settings.VARIANTS:
            whip_settings.set_whip_variant(letter)
            path = illustration_path("whip")
            self.assertEqual(path.name, f"whip_{letter.lower()}.png")
            self.assertTrue(path.is_file(), path)
        self.assertFalse((illustration_path("whip").parent / "whip.png").exists())


class TestWhipAnimation(unittest.TestCase):
    def tearDown(self):
        whip_settings.reset_whip_variant()

    def test_chain_is_articulated_at_least_five_segments(self):
        for letter in whip_settings.VARIANTS:
            chain = whip.get_chain(letter, 0, WHIP_COLOR)
            self.assertGreaterEqual(len(chain.segments), 5)
            self.assertLessEqual(len(chain.segments), 8)
            self.assertGreater(len(chain.handle.faces), 0)
            for seg in chain.segments:
                self.assertGreater(len(seg.faces), 0)
            light = whip.get_chain(letter, 1, WHIP_COLOR)
            self.assertEqual(len(light.segments), 4)

    def test_neighbouring_joints_have_offset_phase(self):
        for letter in whip_settings.VARIANTS:
            bends = whip.chain_bends(7, 1.3, variant=letter)
            spread = sum(abs(bends[j][1] - bends[j - 1][1]) for j in range(1, 7))
            self.assertGreater(spread, 0.3, (letter, bends))

    def test_idle_windup_strike_recovery_pose_sequence(self):
        for letter in whip_settings.VARIANTS:
            points = {
                "idle": _pose(letter, 0.4, None).tip(),
                "windup": _pose(letter, 0.4, 0.16).tip(),
                "strike": _pose(letter, 0.4, 0.50).tip(),
                "recovery": _pose(letter, 0.4, 0.90).tip(),
            }

            def dist(a, b):
                return math.dist(points[a], points[b])

            self.assertGreater(dist("idle", "windup"), 0.25, letter)
            self.assertGreater(dist("windup", "strike"), 0.25, letter)
            self.assertGreater(dist("strike", "recovery"), 0.15, letter)
            self.assertGreater(dist("idle", "strike"), 0.15, letter)
            # Recovery lands back on the idle pose (continuous loop).
            tail = _pose(letter, 0.4, 0.999).tip()
            rest = _pose(letter, 0.4, None).tip()
            self.assertLess(math.dist(tail, rest), 0.12, letter)

    def test_snap_is_a_fast_tip_crack_not_a_rigid_turn(self):
        for letter in whip_settings.VARIANTS:
            chain = whip.get_chain(letter, 0, WHIP_COLOR)
            lengths = chain.lengths

            def tip(progress):
                pose = whip.WhipPose(len(lengths), lengths)
                pose.update(0.4, False, False, progress, letter)
                return pose.tip()

            speeds = []
            prev = tip(0.32)
            samples = 40
            for i in range(1, samples + 1):
                progress = 0.32 + 0.42 * (i / samples)
                current = tip(progress)
                speeds.append((progress, math.dist(current, prev)))
                prev = current
            peak_progress, peak_speed = max(speeds, key=lambda item: item[1])
            mean_speed = sum(s for _p, s in speeds) / len(speeds)
            # The crack sits late in the strike and is much faster than average.
            self.assertGreater(peak_progress, 0.62, letter)
            self.assertGreater(peak_speed, 3.0 * mean_speed, letter)
            # The lash curls at the crack: tip segment and root segment are
            # far from aligned (a rigid bat would keep dot == 1).
            pose = _pose(letter, 0.4, 0.68)
            dot = sum(pose.bases[0][axis * 3 + 2] * pose.bases[-1][axis * 3 + 2]
                      for axis in range(3))
            self.assertLess(dot, 0.5, letter)
            # Idle also breathes instead of staying frozen.
            a = _pose(letter, 0.0, None).tip()
            b = _pose(letter, 0.35, None).tip()
            self.assertGreater(math.dist(a, b), 0.005, letter)

    def test_pose_pool_reuses_preallocated_storage(self):
        pool = whip.get_pose_pool("A", 0, WHIP_COLOR)
        self.assertIs(pool, whip.get_pose_pool("A", 0, WHIP_COLOR))
        bends_id, bases_id, pos_id = id(pool.bends), id(pool.bases), id(pool.positions)
        speeds = []
        previous = pool.update(0.0, False, False, 0.0, "A").tip()
        for i in range(1, 12):
            pose = pool.update(0.4, False, False, 0.2 + i * 0.05, "A")
            self.assertIs(pose, pool)
            current = pose.tip()
            speeds.append(math.dist(current, previous))
            previous = current
        self.assertEqual(id(pool.bends), bends_id)
        self.assertEqual(id(pool.bases), bases_id)
        self.assertEqual(id(pool.positions), pos_id)
        self.assertEqual(len(pool.bends), 7)
        self.assertGreater(max(speeds), 0.01)


class TestWhipSignature(unittest.TestCase):
    def test_unidentified_never_leaks_blessing_or_curse(self):
        hidden = types.SimpleNamespace(known_gear=set(), identified_gear=set())
        for key in ("whip", "whip+1", "whip+3", "whip!curse1",
                    "whip!curse3", "whip+2!curse2"):
            self.assertIsNone(whip.visual_signature(key, hidden), key)

    def test_identified_blessed_is_golden_and_cursed_is_crimson(self):
        known = types.SimpleNamespace(
            known_gear={"whip", "whip+1", "whip+2", "whip+3",
                        "whip!curse1", "whip!curse2", "whip!curse3",
                        "whip+2!curse2"},
            identified_gear=set())
        self.assertIsNone(whip.visual_signature("whip", known))
        self.assertIsNone(whip.visual_signature("sword+2", known))
        gold1 = whip.visual_signature("whip+1", known)
        gold3 = whip.visual_signature("whip+3", known)
        self.assertEqual(gold1[0], (255, 214, 96))
        self.assertEqual(gold3[0], (255, 214, 96))
        self.assertGreater(gold3[1], gold1[1])
        red2 = whip.visual_signature("whip!curse2", known)
        red3 = whip.visual_signature("whip!curse3", known)
        self.assertEqual(red2[0], (172, 26, 34))
        self.assertGreater(red3[1], red2[1])
        # A cursed, upgraded piece is shown as cursed.
        self.assertEqual(
            whip.visual_signature("whip+2!curse2", known)[0], (172, 26, 34))


class TestWhipUiAndStats(unittest.TestCase):
    def tearDown(self):
        whip_settings.reset_whip_variant()

    def test_icon_preview_differs_per_variant(self):
        import pygame
        from game.render3d.preview import draw_item_preview

        pygame.init()
        blobs = []
        for letter in whip_settings.VARIANTS:
            whip_settings.set_whip_variant(letter)
            surface = pygame.Surface((160, 160), pygame.SRCALPHA)
            draw_item_preview(surface, pygame.Rect(4, 4, 152, 152),
                              item_visual("whip"), WHIP_COLOR, 0.55,
                              relative=True)
            blobs.append(pygame.image.tostring(surface, "RGBA"))
        self.assertEqual(len(set(blobs)), 3)

    def test_whip_stats_and_identification_text_unchanged(self):
        weapon = WEAPONS["whip"]
        self.assertEqual(weapon_category("whip"), "whip")
        self.assertEqual((weapon.dice.count, weapon.dice.sides, weapon.dice.bonus),
                         (1, 6, 2))
        self.assertEqual(weapon.hit_bonus, 1)
        self.assertEqual(weapon.str_req, 12)
        self.assertFalse(weapon.ranged)
        self.assertEqual(dice_range(weapon.dice, 0), (3, 8))
        self.assertEqual(dice_range(weapon.dice, 2), (5, 10))
        hidden = types.SimpleNamespace(known_gear=set(), identified_gear=set(),
                                       equipped_gear_seen=set())
        known = types.SimpleNamespace(known_gear={"whip+2", "whip!curse2"},
                                      identified_gear=set())
        self.assertEqual(item_display_name("whip+2", hidden), "Ostor")
        self.assertEqual(item_display_name("whip+2", known), "Ostor +2")
        self.assertIn("átkozott -2", item_display_name("whip!curse2", known))


if __name__ == "__main__":
    unittest.main()
