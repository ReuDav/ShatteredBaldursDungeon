"""Tests for the weapon-fit harness: hilt annotation and self-harm detector."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from helper import weapon_fit_harness as harness  # noqa: E402
from game import whip_settings  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d.models import two_handed_grip_delta  # noqa: E402


class TestGripAnnotation(unittest.TestCase):
    def test_every_weapon_has_explicit_grip_bounds_and_hilt_segments(self):
        self.assertEqual(len(WEAPONS), 67)
        for key in WEAPONS:
            with self.subTest(weapon=key):
                spec = wp.grip_spec(key)
                bounds = spec["grip_bounds"]
                self.assertIn("z_min", bounds)
                self.assertIn("z_max", bounds)
                self.assertEqual(bounds["tolerance"], wp.GRIP_TOLERANCE_M)
                self.assertIsInstance(bounds["whole"], bool)
                self.assertLessEqual(bounds["z_min"], 0.0)
                self.assertGreaterEqual(bounds["z_max"], 0.0)
                self.assertIsInstance(spec["hilt_segments"], tuple)
                self.assertTrue(spec["hilt_segments"])
                names = [seg["name"] for seg in spec["hilt_segments"]]
                if spec["family"] == "whip":
                    self.assertEqual(names, ["handle"])
                    # The handle spans pommel to lash mount (z 0.24).
                    self.assertAlmostEqual(bounds["z_max"], 0.240, places=3)
                if two_handed_grip_delta(key) is not None:
                    self.assertIsNotNone(two_handed_grip_delta(key))
                    if not bounds["whole"]:
                        self.assertIn("off_hand_grip", names)

    def test_two_handed_grip_heights_share_one_source(self):
        for key in WEAPONS:
            with self.subTest(weapon=key):
                delta = two_handed_grip_delta(key)
                self.assertEqual(delta, wp.off_hand_grip_z(key))
                if delta is not None:
                    self.assertLess(delta, 0.0)

    def test_flat_and_worn_weapons_are_whole_grip_bodies(self):
        for key in ("shuriken", "boomerang", "heavy_boomerang", "bolas",
                    "throwing_stone", "force_cube", "knuckleduster",
                    "stone_gauntlet", "quarterstaff"):
            with self.subTest(weapon=key):
                self.assertTrue(wp.grip_bounds(key)["whole"])
                self.assertEqual(wp.hilt_segments(key)[0]["name"], "palm_body")

    def test_whip_variant_a_is_the_loaded_default(self):
        self.assertEqual(whip_settings.whip_variant(), "A")
        spec = wp.grip_spec("whip")
        self.assertEqual(spec["family"], "whip")
        self.assertTrue(wp.grip_bounds("whip+2!curse2")["z_max"]
                        == wp.grip_bounds("whip")["z_max"])


class TestCutDetector(unittest.TestCase):
    def test_collision_stats_only_counts_non_hilt_beyond_tolerance(self):
        colliders = [{"bone": "right_forearm", "kind": "capsule",
                      "a": (0.0, 0.0, 0.0), "b": (0.0, 0.0, -0.4), "r": 0.06}]
        point = harness.np.asarray([(0.02, 0.0, -0.2)], dtype=float)
        hit = harness._collision_stats(point, harness.np.array([False]),
                                       colliders, 0.012)
        self.assertIsNotNone(hit)
        depth, contact, normal, bone = hit
        self.assertAlmostEqual(depth, 0.04, places=6)
        self.assertEqual(bone, "right_forearm")
        self.assertEqual(len(contact), 3)
        self.assertEqual(len(normal), 3)
        # Hilt points are allowed to touch the hand.
        self.assertIsNone(harness._collision_stats(
            point, harness.np.array([True]), colliders, 0.012))
        # Within tolerance the contact is allowed.
        shallow = harness.np.asarray([(0.052, 0.0, -0.2)], dtype=float)
        self.assertIsNone(harness._collision_stats(
            shallow, harness.np.array([False]), colliders, 0.012))

    def test_current_calibration_has_zero_self_hits_for_all_weapons(self):
        report = harness.analyze_all()
        s = report["summary"]
        self.assertEqual(s["weapons"], 67)
        self.assertEqual(s["pass"], 67)
        self.assertEqual(s["needs_offset"], 0)
        self.assertEqual(s["total_collisions"], 0)
        self.assertEqual(s["variant_checks"], 67 * 7)
        self.assertEqual({row["weapon_id"] for row in report["weapons"]},
                         set(WEAPONS))
        for row in report["weapons"]:
            self.assertEqual(row["status"], "PASS", row["weapon_id"])
            self.assertEqual(row["self_hit_hp"], 0.0, row["weapon_id"])
            self.assertEqual(row["max_penetration_mm"], 0.0,
                             row["weapon_id"])
            self.assertEqual(row["variants_status"], "PASS")
        whip_row = next(r for r in report["weapons"]
                        if r["weapon_id"] == "whip")
        self.assertEqual(whip_row["variant"], "A")
        self.assertEqual(report["whip_variant"], "A")

    def test_forced_cut_is_logged_with_all_required_fields(self):
        original = harness.scene_pose

        def broken_scene(key, progress=None, hit_fraction=None, time_s=0.0):
            scene = original(key, progress, hit_fraction, time_s)
            part = next(p for p in scene["parts"] if p["role"] == "weapon")
            part["offset"] = harness.SHOULDER_R
            part["extra"] = (0.0, 0.0, -0.20)
            part["basis"] = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
            return scene

        with mock.patch.object(harness, "scene_pose", side_effect=broken_scene):
            result = harness.run_weapon("sword", collect_events=True)
        self.assertEqual(result["status"], "NEEDS_OFFSET")
        self.assertGreater(result["self_hit_hp"], 0.0)
        self.assertGreater(result["max_penetration_mm"], 0.0)
        self.assertTrue(result["collisions"])
        required = {"weapon_id", "variant", "phase", "t_norm",
                    "penetration_depth", "contact_point", "hand_bone"}
        for event in result["collisions"]:
            self.assertTrue(required.issubset(event))
            self.assertEqual(event["weapon_id"], "sword")
            self.assertGreater(event["penetration_depth"], wp.GRIP_TOLERANCE_M)

    def test_baseline_before_has_failures_and_after_is_clean(self):
        before = harness.BASELINE_BEFORE
        self.assertEqual(len(before), 67)
        failing = [k for k, v in before.items() if v["status"] != "PASS"]
        self.assertGreater(len(failing), 0)
        self.assertIn("sword", failing)
        self.assertIn("bow", failing)
        self.assertEqual(before["whip"]["status"], "PASS")
        report = harness.analyze_all()
        harness.attach_before(report)
        for row in report["weapons"]:
            self.assertEqual(row["status"], "PASS")
            self.assertIn("before_self_hit_hp", row)
            self.assertIn("before_max_penetration_mm", row)
            self.assertEqual(row["before_status"],
                             before[row["weapon_id"]]["status"])


class TestReportsAndView(unittest.TestCase):
    def test_reports_write_json_csv_and_summary(self):
        report = harness.analyze_all()
        harness.attach_before(report)
        with tempfile.TemporaryDirectory() as tmp:
            json_path, csv_path, txt_path = harness.write_reports(
                report, Path(tmp))
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["pass"], 67)
            self.assertIn("weapons", data)
            self.assertIn("collisions", data)
            lines = csv_path.read_text(encoding="utf-8").splitlines()
            header = lines[0].split(",")
            for column in ("weapon_id", "status", "before_status",
                           "self_hit_hp", "before_self_hit_hp",
                           "max_penetration_mm",
                           "before_max_penetration_mm", "family"):
                self.assertIn(column, header)
            self.assertEqual(len(lines), len(WEAPONS) + 1)
            self.assertIn("PASS: 67", txt_path.read_text(encoding="utf-8"))

    def test_visual_debug_frame_captures_headless(self):
        from helper.weapon_fit_view import render_still
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.png"
            code = render_still(str(path), "whip", "snap")
            self.assertEqual(code, 0)
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 5000)


if __name__ == "__main__":
    unittest.main()
