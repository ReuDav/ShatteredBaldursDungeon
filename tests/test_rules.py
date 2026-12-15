"""Rule-math tests (no pygame)."""

import unittest

from game.core.dice_and_rules import (
    Dice,
    DiceRoller,
    Roll,
    ability_mod,
    attack_roll,
    effective_ac,
    level_for_xp,
    parse_dice,
    roll_damage,
    saving_throw,
)
from game.core.status import StatusSet, burning, corrosion, shielded, stunned


class ScriptedRoller(DiceRoller):
    """Deterministic roller: fixed d20 queue and fixed damage faces."""

    def __init__(self, d20_values=()):
        super().__init__(seed=0)
        self.d20_values = list(d20_values)

    def d20(self):
        self.roll_count += 1
        return self.d20_values.pop(0) if self.d20_values else 10

    def roll(self, count, sides, bonus=0, label=""):
        faces = [4 + index for index in range(count)]
        self.roll_count += count
        result = Roll(faces, sides, bonus, label)
        self.history.append(result)
        return result


class TestDiceNotation(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_dice("2d6+3"), Dice(2, 6, 3))
        self.assertEqual(parse_dice("d20"), Dice(1, 20, 0))
        self.assertEqual(parse_dice("1d8 - 1"), Dice(1, 8, -1))
        self.assertEqual(parse_dice("3D4").bonus, 0)

    def test_invalid(self):
        for text in ("", "d", "2x6", "0d6", "1d7"):
            with self.assertRaises(ValueError):
                parse_dice(text)

    def test_bounds_and_seed(self):
        a = DiceRoller(seed=11)
        b = DiceRoller(seed=11)
        rolls_a = [a.roll(2, 6, 1).total for _ in range(20)]
        rolls_b = [b.roll(2, 6, 1).total for _ in range(20)]
        self.assertEqual(rolls_a, rolls_b)
        self.assertTrue(all(3 <= value <= 13 for value in rolls_a))

    def test_ability_modifier(self):
        self.assertEqual(ability_mod(16), 3)
        self.assertEqual(ability_mod(15), 2)
        self.assertEqual(ability_mod(14), 2)
        self.assertEqual(ability_mod(10), 0)
        self.assertEqual(ability_mod(9), -1)
        self.assertEqual(ability_mod(8), -1)
        self.assertEqual(ability_mod(3), -4)
        self.assertEqual(ability_mod(20), 5)

    def test_effective_ac(self):
        # base 10, chain (-4), DEX +2, shield -1 -> 3
        self.assertEqual(effective_ac(10, -4, 2, -1), 3)
        self.assertEqual(effective_ac(10, 0, 0, 0), 10)


class TestAttacks(unittest.TestCase):
    def test_thac0_hit_and_miss(self):
        # THAC0 19, AC 3 -> threshold 16. 15 + 2 + 1 = 18 -> hit.
        roller = ScriptedRoller([15])
        hit = attack_roll(roller, thac0=19, ac=3, str_hit_mod=2, prof_bonus=1)
        self.assertTrue(hit.hit)
        self.assertEqual(hit.threshold, 16)
        self.assertFalse(hit.crit)

        roller = ScriptedRoller([11])
        miss = attack_roll(roller, thac0=19, ac=3, str_hit_mod=2, prof_bonus=1)
        self.assertFalse(miss.hit)
        self.assertEqual(miss.total, 14)

    def test_natural_twenty_and_one(self):
        roller = ScriptedRoller([20])
        crit = attack_roll(roller, thac0=19, ac=-10, str_hit_mod=0, prof_bonus=0)
        self.assertTrue(crit.hit)
        self.assertTrue(crit.crit)

        roller = ScriptedRoller([1])
        fumble = attack_roll(roller, thac0=5, ac=20, str_hit_mod=0, prof_bonus=0)
        self.assertFalse(fumble.hit)
        self.assertTrue(fumble.fumble)

    def test_ascending_mode(self):
        # AC 3 converts to an ascending threshold of 17.
        roller = ScriptedRoller([14])
        result = attack_roll(roller, thac0=19, ac=3, str_hit_mod=2, prof_bonus=1,
                             mode="ascending")
        self.assertEqual(result.threshold, 17)
        self.assertTrue(result.hit)

    def test_log_line_is_plain_language(self):
        roller = ScriptedRoller([15])
        result = attack_roll(roller, thac0=19, ac=3, str_hit_mod=2, prof_bonus=1)
        line = result.describe("Hős", "Goblin")
        self.assertIn("TALÁLAT", line)
        self.assertNotIn("d20", line)
        self.assertNotIn("THAC0", line)
        self.assertNotIn("AC", line)


class TestDamage(unittest.TestCase):
    def test_plain_damage(self):
        roller = ScriptedRoller()
        damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, weapon_mod=1)
        # 4 + 5 + 1 + 2 + 1 = 13
        self.assertEqual(damage.raw, 13)
        self.assertEqual(damage.final, 13)

    def test_critical_doubles_dice(self):
        roller = ScriptedRoller()
        damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, crit=True)
        self.assertEqual(len(damage.dice.dice), 4)
        self.assertEqual(damage.raw, 4 + 5 + 6 + 7 + 1 + 2)

    def test_dr_and_resistance(self):
        roller = ScriptedRoller()
        damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, weapon_mod=1,
                             flat_dr=2, resist_pct=0.25)
        self.assertEqual(damage.raw, 13)
        self.assertEqual(damage.final, 8)   # floor((13-2)*0.75) = 8

    def test_minimum_damage_before_mitigation(self):
        roller = ScriptedRoller()
        damage = roll_damage(roller, Dice(1, 4), str_mod=-5)
        self.assertEqual(damage.raw, 1)
        self.assertEqual(damage.final, 1)


class TestSavingThrows(unittest.TestCase):
    def test_success_and_failure(self):
        roller = ScriptedRoller([12])
        result = saving_throw(roller, dc=14, save_bonus=1, stat_mod=1)
        self.assertTrue(result.success)     # 12+1+1 = 14
        self.assertEqual(result.total, 14)

        roller = ScriptedRoller([8])
        result = saving_throw(roller, dc=14, stat_mod=1)
        self.assertFalse(result.success)
        self.assertIn("SIKERTELEN", result.describe("Méreg"))

    def test_flat_dc_not_reachable(self):
        roller = ScriptedRoller([19])
        result = saving_throw(roller, dc=30, stat_mod=5)
        self.assertFalse(result.success)


class TestStatuses(unittest.TestCase):
    def test_tick_and_expiry(self):
        statuses = StatusSet()
        statuses.add(burning(duration=3.0, damage=2))
        events = statuses.tick(1.0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][1], 2)
        events = statuses.tick(2.0)
        self.assertEqual(len(events), 2)
        self.assertFalse(statuses.has("burn"))

    def test_washable_corrosion(self):
        statuses = StatusSet()
        statuses.add(corrosion())
        self.assertTrue(statuses.has("corrosion"))
        self.assertEqual(statuses.ac_mod, 2)
        removed = statuses.clear_washable()
        self.assertEqual(removed, ["corrosion"])
        self.assertFalse(statuses.has("corrosion"))

    def test_shield_and_stun_modifiers(self):
        statuses = StatusSet()
        statuses.add(shielded(8.0, 2))
        self.assertEqual(statuses.ac_mod, -2)
        statuses.add(stunned(1.0))
        self.assertTrue(statuses.stunned)
        self.assertEqual(statuses.speed_multiplier, 1.0)


class TestLevels(unittest.TestCase):
    def test_level_thresholds(self):
        # 5 + level * 5 XP to cross each level, 1 -> 30.
        self.assertEqual(level_for_xp(0), 1)
        self.assertEqual(level_for_xp(9), 1)
        self.assertEqual(level_for_xp(10), 2)
        self.assertEqual(level_for_xp(25), 3)
        self.assertEqual(level_for_xp(45), 4)
        self.assertEqual(level_for_xp(70), 5)
        self.assertEqual(level_for_xp(999999), 30)


if __name__ == "__main__":
    unittest.main()
