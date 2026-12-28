"""Weapon carry tilt, palm grip and two-handed pose checks."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.items import WEAPONS, item_visual, split_upgrade, weapon_is_two_handed  # noqa: E402
from game.render3d.models import (  # noqa: E402
    TWO_HANDED_HELD_SCALE, build_model, build_weapon_in_hand,
    two_handed_grip_delta,
)
from game.render3d.renderer3d import (  # noqa: E402
    ARM_LENGTH, _arm_ik, _held_basis, two_handed_weapon_pose,
    weapon_hold_tilt,
)

TWO_HANDED_MELEE = (
    "greatsword", "broadsword", "battle_axe", "war_hammer",
    "greataxe", "glaive", "war_scythe", "quarterstaff",
)
RIGHT_SHOULDER = (0.235, -0.01, 0.84)
LEFT_SHOULDER = (-0.235, -0.01, 0.84)


def _bounds(mesh):
    xs = [v[0] for v in mesh.vertices]
    ys = [v[1] for v in mesh.vertices]
    zs = [v[2] for v in mesh.vertices]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def _arm_hand(shoulder, pitch, roll, stretch):
    y0 = ARM_LENGTH * stretch * math.sin(pitch)
    z0 = -ARM_LENGTH * stretch * math.cos(pitch)
    return (shoulder[0] - y0 * math.sin(roll),
            shoulder[1] + y0 * math.cos(roll),
            shoulder[2] + z0)


class TestWeaponCarryTilt(unittest.TestCase):
    def test_every_weapon_has_a_finite_carry_tilt(self):
        for key in WEAPONS:
            with self.subTest(weapon=key):
                forward, outward = weapon_hold_tilt(key)
                self.assertTrue(math.isfinite(forward), key)
                self.assertTrue(math.isfinite(outward), key)
                self.assertGreater(forward, 0.0, key)
                self.assertGreater(outward, 0.0, key)
                self.assertLess(forward, 0.8, key)
                self.assertLess(outward, 0.7, key)

    def test_upgrades_keep_the_same_tilt(self):
        for key in ("sword", "hand_axe", "spear", "greatsword"):
            with self.subTest(weapon=key):
                self.assertEqual(weapon_hold_tilt(key),
                                 weapon_hold_tilt(key + "+3"))

    def test_carry_basis_rotates_the_blade_forward_and_outward(self):
        basis = _held_basis(0.0, 0.32, 0.34)
        # Local +Z (blade up) maps to a forward (-Y) and outward (+X) vector.
        up_x, up_y, up_z = basis[2], basis[5], basis[8]
        self.assertGreater(up_x, 0.0)
        self.assertLess(up_y, 0.0)
        self.assertGreater(up_z, 0.8)

    def test_one_handed_weapon_mesh_is_centred_on_the_palm(self):
        # The hand grips the haft just above the pommel: some haft stays
        # below the palm and the blade rises above it.
        for key in ("dagger", "sword", "hand_axe", "mace", "spear", "bow"):
            with self.subTest(weapon=key):
                mesh = build_weapon_in_hand(key, (190, 190, 190))
                zs = [v[2] for v in mesh.vertices]
                self.assertLessEqual(min(zs), 0.02, key)
                self.assertGreater(max(zs), 0.18, key)


class TestTwoHandedGrip(unittest.TestCase):
    def test_only_heavy_melee_two_handed_weapons_use_the_grip_pose(self):
        with_grip = {key for key in WEAPONS
                     if two_handed_grip_delta(key) is not None}
        self.assertEqual(with_grip, set(TWO_HANDED_MELEE))
        for key in TWO_HANDED_MELEE:
            with self.subTest(weapon=key):
                self.assertTrue(weapon_is_two_handed(key), key)
                self.assertLess(two_handed_grip_delta(key), 0.0, key)
                self.assertEqual(two_handed_grip_delta(key),
                                 two_handed_grip_delta(key + "+2"))

    def test_ranged_two_handed_weapons_keep_their_own_pose(self):
        for key in ("bow", "shortbow", "longbow", "composite_longbow",
                    "crossbow", "light_crossbow", "heavy_crossbow"):
            with self.subTest(weapon=key):
                self.assertTrue(weapon_is_two_handed(key), key)
                self.assertIsNone(two_handed_grip_delta(key), key)

    def test_two_handed_held_model_is_longer_and_thicker(self):
        for key in TWO_HANDED_MELEE:
            with self.subTest(weapon=key):
                color = WEAPONS[key].color
                ground = build_model(item_visual(key), color)
                held = build_weapon_in_hand(key, color)
                gx, _gy, gz = _bounds(ground)
                hx, _hy, hz = _bounds(held)
                self.assertGreater(hz, gz * TWO_HANDED_HELD_SCALE, key)
                self.assertGreater(hx, gx * TWO_HANDED_HELD_SCALE * 1.04, key)

    def test_long_weapons_reach_two_thirds_of_the_hero(self):
        hero = max(_bounds(build_model(f"player_{kind}"))[2]
                   for kind in ("harcos", "varazslo", "zsivany", "koborlo"))
        for key in (*TWO_HANDED_MELEE, "spear", "trident", "mage_staff",
                    "longbow", "composite_longbow"):
            with self.subTest(weapon=key):
                held = _bounds(build_weapon_in_hand(key, WEAPONS[key].color))[2]
                self.assertGreaterEqual(held, hero * 2.0 / 3.0)

    def test_lengthening_leaves_the_lower_grip_where_the_left_hand_is(self):
        from game.render3d.models import _LONG_HELD
        for key in TWO_HANDED_MELEE:
            with self.subTest(weapon=key):
                z = two_handed_grip_delta(key)
                marks = _LONG_HELD[key]
                (a, na), (b, nb) = next(p for p in zip(marks, marks[1:]) if z <= p[1][0])
                self.assertAlmostEqual(na + (z - a) * (nb - na) / (b - a), z, delta=0.02)

    def test_two_handed_weapon_is_clearly_bigger_than_its_one_handed_kin(self):
        pairs = (("greatsword", "longsword"), ("greataxe", "hand_axe"),
                 ("battle_axe", "hand_axe"), ("war_hammer", "mace"))
        for two_hand, one_hand in pairs:
            with self.subTest(pair=(two_hand, one_hand)):
                a = _bounds(build_weapon_in_hand(two_hand,
                                                 WEAPONS[two_hand].color))[2]
                b = _bounds(build_weapon_in_hand(one_hand,
                                                 WEAPONS[one_hand].color))[2]
                self.assertGreater(a, b * 1.18, (two_hand, one_hand))

    def test_both_hands_stay_on_the_grip_in_every_pose(self):
        for key in TWO_HANDED_MELEE:
            sep = two_handed_grip_delta(key)
            for moving, sprint in ((False, False), (True, False), (True, True)):
                for progress in (None, 0.0, 0.15, 0.28, 0.42, 0.56, 0.70,
                                 0.86, 1.0):
                    with self.subTest(weapon=key, moving=moving,
                                      sprint=sprint, progress=progress):
                        basis, origin, left = two_handed_weapon_pose(
                            key, sep, 0.7, moving=moving, sprint=sprint,
                            attack_progress=progress)
                        # Left target sits on the weapon axis at the lower grip.
                        ux, uy, uz = basis[2], basis[5], basis[8]
                        for i, (actual, expected) in enumerate(zip(
                                left, (origin[0] + ux * sep,
                                       origin[1] + uy * sep,
                                       origin[2] + uz * sep))):
                            self.assertAlmostEqual(actual, expected, places=6)
                        right_ik = _arm_ik(RIGHT_SHOULDER, origin)
                        left_ik = _arm_ik(LEFT_SHOULDER, left)
                        self.assertAlmostEqual(right_ik[2], 1.0,
                                               delta=0.002, msg=key)
                        self.assertAlmostEqual(left_ik[2], 1.0,
                                               delta=0.002, msg=key)
                        right_hand = _arm_hand(RIGHT_SHOULDER, *right_ik)
                        left_hand = _arm_hand(LEFT_SHOULDER, *left_ik)
                        for i in range(3):
                            self.assertAlmostEqual(right_hand[i], origin[i],
                                                   delta=0.002)
                            self.assertAlmostEqual(left_hand[i], left[i],
                                                   delta=0.002)


if __name__ == "__main__":
    unittest.main()
