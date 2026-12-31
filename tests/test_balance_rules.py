"""No set of gear may win the game by itself (see ``helper/balance_report.py``)."""

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "helper"))

import balance_report as B
from game.core.dice_and_rules import BEST_AC, soften_ac
from game.data.items import WEAPONS, upgrade_damage, weapon_is_two_handed

EPIC = ("epic_armor", "epic_shield", "royal_helm")
MELEE = [key for key, weapon in WEAPONS.items() if not weapon.ranged]


class TestArmour(unittest.TestCase):
    def test_armour_class_saturates(self):
        self.assertEqual([soften_ac(n) for n in (9, 1, 0, -1, -2, -3, -6, -40)], [9, 1, 0, -1, -1, -2, -3, BEST_AC])

    def test_the_best_suit_leaves_a_hero_vulnerable(self):
        for floor in (18, 21, 24, 25):
            scrolls = B.progress(floor)[2]
            self.assertGreater(B.melee_chance(floor, B.hero(floor, "longsword", *EPIC)), 0.35, floor)
            every = B.hero(floor, "longsword", *EPIC, up=(0, scrolls - scrolls // 2, scrolls // 2))
            self.assertGreater(B.melee_chance(floor, every), 0.14, floor)

    def test_better_armour_is_still_better(self):
        for floor in (6, 12, 18, 24):
            costs = []
            for kit in (("cloth",), (*B.region_kit(floor), "steel_cap"), EPIC):
                hero = B.hero(floor, "longsword", *kit)
                hero.stats["STR"] = 19              # strong enough for all of it
                costs.append(B.cost(floor, hero)[1])
            self.assertGreater(costs[0], costs[1])
            self.assertGreater(costs[1] * 1.03, costs[2])

    def test_a_worked_on_set_beats_a_lucky_find(self):
        for floor in (12, 18, 24):
            up = B.progress(floor)[2]
            own = B.hero(floor, "longsword", *B.region_kit(floor), "steel_cap", up=(up - up // 2, up // 4, up // 4))
            self.assertLess(B.cost(floor, own)[1], 0.8 * B.cost(floor, B.hero(floor, "longsword", *EPIC))[1])


class TestStrength(unittest.TestCase):
    def test_an_early_epic_find_is_too_heavy(self):
        """Found on the sixth floor the best suit is hardly better than one's own."""
        own = B.cost(6, B.hero(6, "sword", *B.region_kit(6), "steel_cap"))[1]
        self.assertGreater(B.cost(6, B.hero(6, "sword", *EPIC))[1], 0.95 * own)


class TestWeapons(unittest.TestCase):
    def test_higher_tiers_hit_harder(self):
        for level in (0, 12):
            rows = {row[0]: row[2] for row in B.weapon_rows(24, level, strength=20) if row[0] in MELEE}
            for two in (False, True):
                group = [key for key in MELEE if weapon_is_two_handed(key) == two]
                mean = {tier: [rows[k] for k in group if WEAPONS[k].tier == tier] for tier in range(1, 6)}
                means = [sum(v) / len(v) for v in mean.values() if v]
                self.assertEqual(means, sorted(means), (level, two))

    def test_no_first_tier_weapon_among_the_best(self):
        for level in (0, 6, 12):
            best = [row[0] for row in sorted(B.weapon_rows(24, level), key=lambda row: -row[2]) if row[0] in MELEE][:12]
            self.assertTrue(all(WEAPONS[key].tier > 1 for key in best), best)

    def test_several_ways_lead_to_the_end(self):
        """Sword and shield, two hands or light armour: none is twice as good."""
        up = B.progress(24)[2]
        ways = (("longsword", "plate", "greatshield"), ("greataxe", "plate", None), ("assassins_blade", "studded", "round_shield"),
                ("katana", "splint", "large_shield"), ("glaive", "chain", None))
        costs = [B.cost(24, B.hero(24, weapon, body, off, "steel_cap", up=(up - up // 2, up // 4, up // 4)))[1]
                 for weapon, body, off in ways]
        self.assertLess(max(costs), 1.6 * min(costs))

    def test_every_upgrade_counts(self):
        for key, weapon in WEAPONS.items():
            steps = [upgrade_damage(weapon, n) for n in range(21)]
            self.assertEqual(steps[0], 0)
            self.assertGreaterEqual(steps[1], 1, key)
            self.assertEqual(steps, sorted(steps), key)
            self.assertGreaterEqual(steps[20], 9, key)

    def test_the_hit_bonus_counts_once(self):
        self.assertFalse(B.DOUBLE_COUNTED)
        self.assertTrue(B.hero(5, "dagger").attack_style().hit_counted)


if __name__ == "__main__":
    unittest.main()
