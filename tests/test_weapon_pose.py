"""Tests for the unified weapon grip convention and detailed attack phases."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.items import WEAPONS, weapon_is_two_handed  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d.models import build_weapon_in_hand  # noqa: E402
from game.render3d.renderer3d import _held_basis  # noqa: E402

ALL_FAMILIES = (
    "whip", "dagger", "sword", "two_handed_sword", "axe", "blunt", "fist",
    "polearm", "sweep_polearm", "staff", "thrown", "bow", "crossbow",
    "unarmed",
)


class TestGripConvention(unittest.TestCase):
    def test_every_weapon_has_an_explicit_family_and_grip_spec(self):
        for key in WEAPONS:
            with self.subTest(weapon=key):
                self.assertIn(key, wp._WEAPON_FAMILY)
                spec = wp.grip_spec(key)
                self.assertIn(spec["family"], ALL_FAMILIES)
                self.assertEqual(spec["anchor"], wp.PALM_ANCHOR)
                self.assertEqual(spec["anchor"], (0.0, 0.0, 0.0))
                self.assertEqual(spec["axis"], wp.BLADE_AXIS)
                self.assertEqual(spec["axis"], (0.0, 0.0, 1.0))
                self.assertEqual(spec["forward"], (0.0, -1.0, 0.0))
                self.assertEqual(spec["main_hand"], "right")
                self.assertEqual(spec["two_handed"], weapon_is_two_handed(key))
                self.assertEqual(spec["off_hand"],
                                 "left" if spec["two_handed"] else "")
                bounds = spec["grip_bounds"]
                self.assertLessEqual(bounds["z_min"], 0.0)
                self.assertGreaterEqual(bounds["z_max"], 0.0)
                self.assertEqual(bounds["tolerance"], wp.GRIP_TOLERANCE_M)
                self.assertGreater(len(spec["hilt_segments"]), 0)
                for segment in spec["hilt_segments"]:
                    self.assertIn("name", segment)
                    self.assertLessEqual(segment["z_min"], segment["z_max"])
                self.assertTrue(math.isfinite(wp.carry_arm_pitch(key)))
                fwd, out = spec["tilt"]
                self.assertTrue(math.isfinite(fwd) and math.isfinite(out))
                self.assertGreater(fwd, 0.0)
                self.assertGreater(out, 0.0)
                self.assertGreater(spec["recovery_s"], 0.0)
                # Upgrades share the exact same calibration.
                self.assertEqual(wp.grip_spec(key + "+3"), spec)

    def test_held_model_origin_is_the_palm_and_blade_points_along_z(self):
        for key in WEAPONS:
            with self.subTest(weapon=key):
                spec = wp.grip_spec(key)
                mesh = build_weapon_in_hand(key, WEAPONS[key].color)
                self.assertTrue(mesh.vertices and mesh.faces)
                zs = [v[2] for v in mesh.vertices]
                if spec["flat"]:
                    # Flat thrown objects stay close to the palm.
                    self.assertGreater(min(zs), -0.25, key)
                    self.assertLess(max(zs), 0.35, key)
                else:
                    # Some haft stays below the palm and the head rises above.
                    self.assertLessEqual(min(zs), 0.05, key)
                    self.assertGreater(max(zs), 0.08, key)
                # Carry basis tilts +Z toward the hero's forward (-Y) and
                # outward (+X), never upside-down or 90 degrees sideways.
                fwd, out = spec["tilt"]
                basis = _held_basis(0.0, fwd, out)
                up_x, up_y, up_z = basis[2], basis[5], basis[8]
                self.assertGreater(up_z, 0.55, key)
                self.assertGreater(up_x, 0.0, key)
                self.assertLess(up_y, 0.0, key)

    def test_family_groups_cover_the_database_without_overlap(self):
        seen = {}
        for family, keys in wp._FAMILY_MEMBERS.items():
            for key in keys:
                self.assertNotIn(key, seen, key)
                seen[key] = family
        self.assertEqual(set(seen), set(WEAPONS))
        self.assertEqual(sum(len(keys) for keys in wp._FAMILY_MEMBERS.values()),
                         len(WEAPONS))
        self.assertTrue(all(key in wp.FAMILY_LABELS
                            for key in wp._FAMILY_MEMBERS))
        self.assertIn("unarmed", wp.FAMILY_LABELS)
        self.assertEqual(wp.weapon_family(None), "unarmed")
        self.assertEqual(wp.weapon_family(""), "unarmed")


class TestDetailedAttackPhases(unittest.TestCase):
    def test_every_family_has_windup_snap_follow_through_and_recovery(self):
        hit = 0.55
        for family in ALL_FAMILIES:
            with self.subTest(family=family):
                rest = wp.attack_pose(family, 0.0, hit)
                self.assertAlmostEqual(rest["arm"], 0.0, places=6)
                self.assertAlmostEqual(rest["forward"], 0.0, places=6)

                windup = wp.attack_pose(family, hit * 0.5, hit)
                self.assertEqual(windup["phase"], "windup")
                self.assertAlmostEqual(windup["windup"], 1.0, delta=1e-3)

                snap = wp.attack_pose(family, hit - 1e-4, hit)
                self.assertEqual(snap["phase"], "snap")
                self.assertGreater(snap["strike"], 0.99)

                hold = wp.attack_pose(
                    family, hit + (1.0 - hit) * 0.12 * 0.5, hit)
                self.assertEqual(hold["phase"], "hit-stop")
                self.assertAlmostEqual(hold["strike"], 1.0, delta=1e-6)

                follow = wp.attack_pose(
                    family, hit + (1.0 - hit) * 0.12
                    + (1.0 - hit) * 0.30 * 0.30, hit)
                self.assertEqual(follow["phase"], "follow-through")
                self.assertGreater(follow["follow"], 0.5)

                recovery = wp.attack_pose(family, 0.98, hit)
                self.assertEqual(recovery["phase"], "recovery")
                end = wp.attack_pose(family, 1.0, hit)
                self.assertAlmostEqual(end["arm"], 0.0, places=5)
                self.assertAlmostEqual(end["weapon_pitch"], 0.0, places=5)
                self.assertAlmostEqual(end["forward"], 0.0, places=5)

    def test_snap_signatures_are_distinct_for_every_family(self):
        hit = 0.55
        signatures = {}
        for family in ALL_FAMILIES:
            pose = wp.attack_pose(family, hit - 1e-4, hit)
            sig = tuple(round(pose[key], 4)
                        for key in ("arm", "weapon_pitch", "roll", "forward",
                                    "yaw", "side"))
            self.assertNotIn(sig, signatures, (family, signatures.get(sig)))
            signatures[sig] = family
        self.assertEqual(len(signatures), len(ALL_FAMILIES))

    def test_family_specific_character(self):
        hit = 0.55
        # Dagger: quick low thrust; minimal recovery.
        dagger_w = wp.attack_pose("dagger", hit * 0.5, hit)
        dagger_s = wp.attack_pose("dagger", hit - 1e-4, hit)
        self.assertGreater(dagger_s["forward"], 0.25)
        self.assertLess(dagger_w["arm"], -0.2)
        self.assertLess(wp.recovery_seconds("dagger"),
                        wp.recovery_seconds("sword"))
        # One-handed sword: wide diagonal cut with wrist roll through.
        sword_s = wp.attack_pose("sword", hit - 1e-4, hit)
        self.assertGreater(sword_s["roll"], 0.7)
        self.assertGreater(sword_s["arm"], 0.8)
        # Two-handed sword: higher/longer windup, heavier follow-through,
        # slower weighted recovery than a one-handed sword.
        two_w = wp.attack_pose("two_handed_sword", hit * 0.5, hit)
        self.assertLess(two_w["arm"], -1.5)
        self.assertGreater(wp.recovery_seconds("two_handed_sword"),
                           wp.recovery_seconds("sword"))
        # Axe: overhead chop from a high raised edge.
        axe_w = wp.attack_pose("axe", hit * 0.5, hit)
        self.assertLess(axe_w["arm"], -1.8)
        # Mace/warhammer: heavy vertical blow with impact recoil in follow.
        blunt_f = wp.attack_pose(
            "blunt", hit + (1.0 - hit) * 0.12
            + (1.0 - hit) * 0.30 * 0.25, hit)
        self.assertLess(blunt_f["follow"], 0.9)
        self.assertLess(blunt_f["arm"],
                        wp.attack_pose("blunt", hit - 1e-4, hit)["arm"] - 0.02)
        # Spear: linear thrust reaches forward much more than a sword.
        spear_s = wp.attack_pose("polearm", hit - 1e-4, hit)
        self.assertGreater(spear_s["forward"], sword_s["forward"] + 0.3)
        # Glaive/quarterstaff: sweeping cut with large roll.
        sweep_s = wp.attack_pose("sweep_polearm", hit - 1e-4, hit)
        self.assertGreater(sweep_s["roll"], 0.7)
        self.assertGreater(sweep_s["forward"], 0.1)
        # Bow releases with a small recoil (arm goes backwards past rest).
        bow_s = wp.attack_pose("bow", hit - 1e-4, hit)
        self.assertLess(bow_s["arm"], 0.0)
        # Crossbow releases similarly but stays nearly level.
        cross_s = wp.attack_pose("crossbow", hit - 1e-4, hit)
        self.assertLess(cross_s["weapon_pitch"], -0.15)
        # Wand/staff points forward with a wrist flourish.
        staff_s = wp.attack_pose("staff", hit - 1e-4, hit)
        self.assertGreater(staff_s["forward"], 0.15)
        self.assertGreater(staff_s["roll"], 0.4)
        # Thrown weapon: side/ear draw then hard forward snap.
        thrown_w = wp.attack_pose("thrown", hit * 0.5, hit)
        thrown_s = wp.attack_pose("thrown", hit - 1e-4, hit)
        self.assertLess(thrown_w["arm"], -1.5)
        self.assertGreater(thrown_s["forward"], 0.18)
        # Unarmed jab.
        unarmed_s = wp.attack_pose("unarmed", hit - 1e-4, hit)
        self.assertGreater(unarmed_s["arm"], 0.8)
        self.assertGreater(unarmed_s["forward"], 0.18)
        # Whip: chain family uses the wrist windup and crossing roll.
        whip_s = wp.attack_pose("whip", hit - 1e-4, hit)
        self.assertGreater(whip_s["roll"], 0.5)

    def test_legacy_category_calls_stay_supported(self):
        for category in ("blade", "axe", "blunt", "polearm", "whip",
                         "ranged", "thrown"):
            pose = wp.play_weapon_attack_anim(category, 0.62)
            for key in ("arm", "weapon_pitch", "forward", "roll"):
                self.assertIn(key, pose)
        self.assertEqual(wp.attack_pose("blade", 0.5)["strike"],
                         wp.attack_pose("sword", 0.5)["strike"])
        self.assertEqual(wp.attack_pose("ranged", 0.5)["strike"],
                         wp.attack_pose("bow", 0.5)["strike"])


class TestWhipVariantAActive(unittest.TestCase):
    def tearDown(self):
        from game import whip_settings
        whip_settings.reset_whip_variant()

    def test_variant_a_is_the_default_leather_whip(self):
        from game import whip_settings
        from game.data.items import item_visual
        from game.ui.item_illustrations import illustration_path
        self.assertEqual(whip_settings.whip_variant(), "A")
        self.assertEqual(whip_settings.whip_sprite(), "item_whip_a")
        self.assertEqual(item_visual("whip"), "item_whip_a")
        self.assertEqual(wp.weapon_family("whip"), "whip")
        self.assertEqual(illustration_path("whip").name, "whip_a.png")
        self.assertTrue(illustration_path("whip").is_file())


if __name__ == "__main__":
    unittest.main()
