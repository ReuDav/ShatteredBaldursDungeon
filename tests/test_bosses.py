"""Boss state machine tests using a lightweight fake engine."""

import random
import unittest
from types import SimpleNamespace

from game.bosses.dm300 import DM300, Crystal
from game.bosses.dwarf_king import DwarfKing
from game.bosses.goo import Goo
from game.bosses.tengu import Tengu
from game.bosses.yog_dzewa import FistOfEarth, YogDzewa
from game.core.combat_log import CombatLog
from game.core.entities import Entity
from game.data.bestiary import make_monster


class FakeLevel:
    def __init__(self, floor=5):
        self.floor = floor
        self.entities = []
        self.traps = []
        self.water = True
        self.next_uid = 0

    def is_water(self, x, y):
        return self.water

    def nearest_walkable(self, x, y, attempts=200, rng=None):
        return (x, y)

    def snap_to_floor(self, x, y, radius=8, max_ring=10):
        return (x, y)


class FakeEngine:
    def __init__(self):
        self.log = CombatLog()
        self.player = Entity(300, 300, name="Hős", team="player", max_hp=80)
        self.level = FakeLevel(5)
        self.rng = random.Random(9)
        self.circles = []
        self.beams = []
        self.hazards = []
        self.floaters = []
        self.quakes = []
        self.bursts = []

    def spawn_quake(self, x, y, radius=2.4, life=0.7, color=(206, 170, 96)):
        self.quakes.append((x, y, radius, life))

    def add_burst(self, x, y, color, life=1.1, radius=3.0):
        self.bursts.append((x, y, color))

    def add_floating(self, x, y, text, color=None):
        self.floaters.append((x, y, text, color))

    def spawn_circle(self, x, y, radius_tiles, delay, dice, source, **kwargs):
        circle = SimpleNamespace(x=x, y=y, radius=radius_tiles, delay=delay, dice=dice,
                                 source=source, label=kwargs.get("label", ""),
                                 status_key=kwargs.get("status_key"),
                                 status_duration=kwargs.get("status_duration", 0.0),
                                 status_guaranteed=kwargs.get("status_guaranteed", False),
                                 fired=False, timer=0.0, linger=0.35)
        self.circles.append(circle)
        return circle

    def spawn_beam(self, source, angle, length, delay, dice, **kwargs):
        beam = SimpleNamespace(source=source, angle=angle, length=length, delay=delay,
                               dice=dice, label=kwargs.get("label", ""), end=(source.x, source.y))
        self.beams.append(beam)
        return beam

    def spawn_entity(self, entity):
        self.level.entities.append(entity)
        return entity

    def spawn_near(self, key, x, y, radius_tiles=2.0, elite=False):
        monster = make_monster(key, x + radius_tiles * 4, y + radius_tiles * 4,
                               self.level.floor)
        self.level.entities.append(monster)
        return monster

    def add_hazard(self, *args, **kwargs):
        self.hazards.append((args, kwargs))
        return SimpleNamespace()

    def add_floating(self, *args, **kwargs):
        self.floaters.append(args)

    def teleport_random(self, entity, min_dist_tiles=0.0, max_dist_tiles=0.0):
        entity.x += 64
        return entity.x, entity.y


class TestGoo(unittest.TestCase):
    def test_goo_has_exactly_100_hp(self):
        goo = Goo(100, 100)
        self.assertEqual(goo.max_hp, 100)
        self.assertEqual(goo.hp, 100)

    def test_phase_two_and_slam_telegraph(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        engine.level.entities.append(goo)
        goo.hp = int(goo.max_hp * 0.45)
        goo.slam_timer = 0.0
        goo.update_boss(0.01, engine)
        self.assertEqual(goo.phase, 2)
        self.assertEqual(len(engine.circles), 1)
        self.assertIn("robbanó csapás", engine.circles[0].label.lower())

    def test_water_regeneration(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        goo.hp = 50
        engine.level.water = True
        goo.update_boss(1.30, engine)
        self.assertGreater(goo.hp, 50)

    def test_regeneration_waits_the_full_1_25_seconds(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        goo.hp = 50
        engine.level.water = True
        goo.update_boss(1.20, engine)
        self.assertEqual(goo.hp, 50)
        goo.update_boss(0.10, engine)
        self.assertGreater(goo.hp, 50)

    def test_no_regeneration_on_dry_floor(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        goo.hp = 50
        engine.level.water = False
        goo.update_boss(1.05, engine)
        self.assertEqual(goo.hp, 50)

    def test_goo_does_not_attack_before_it_sees_the_player(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        engine.level.entities.append(goo)
        engine.player.x, engine.player.y = 1200, 1200
        goo.slam_timer = 0.0
        for _ in range(200):
            goo.update_boss(0.05, engine)
        self.assertFalse(goo.alerted)
        self.assertEqual(engine.circles, [])

    def test_goo_attacks_after_it_sees_the_player(self):
        engine = FakeEngine()
        goo = Goo(100, 100)
        engine.level.entities.append(goo)
        goo.slam_timer = 0.0
        goo.update_boss(0.05, engine)
        self.assertTrue(goo.alerted)
        self.assertEqual(len(engine.circles), 1)


class TestTengu(unittest.TestCase):
    def test_tengu_has_200_hp(self):
        tengu = Tengu(100, 100)
        self.assertEqual(tengu.max_hp, 200)
        self.assertEqual(tengu.hp, 200)

    def test_tengu_stays_passive_until_it_sees_the_player(self):
        engine = FakeEngine()
        tengu = Tengu(100, 100)
        engine.level.entities.append(tengu)
        engine.player.x, engine.player.y = 1400, 1400
        tengu.bomb_timer = 0.0
        tengu.teleport_timer = 0.0
        for _ in range(60):
            tengu.update_boss(0.05, engine)
        self.assertFalse(tengu.alerted)
        self.assertTrue(tengu.no_ai)
        self.assertEqual(engine.circles, [])
        self.assertEqual(tengu.phase, 1)

    def test_tengu_attacks_after_it_sees_the_player(self):
        engine = FakeEngine()
        tengu = Tengu(100, 100)
        engine.level.entities.append(tengu)
        tengu.bomb_timer = 0.0
        tengu.update_boss(0.05, engine)
        self.assertTrue(tengu.alerted)
        self.assertFalse(tengu.no_ai)
        self.assertTrue(any("füstbomb" in circle.label.lower()
                            for circle in engine.circles))

    def test_phase_two_summons_and_bombs(self):
        engine = FakeEngine()
        tengu = Tengu(100, 100)
        engine.level.entities.append(tengu)
        tengu.hp = int(tengu.max_hp * 0.4)
        tengu.bomb_timer = 0.0
        tengu.teleport_timer = 0.0
        tengu.update_boss(0.02, engine)
        self.assertEqual(tengu.phase, 2)
        skeletons = [e for e in engine.level.entities
                     if getattr(e, "template_key", "") == "skeleton"]
        self.assertEqual(len(skeletons), 2)
        self.assertGreaterEqual(len(engine.circles), 4)
        self.assertEqual(len(engine.level.traps), 3)


class TestDM300(unittest.TestCase):
    def _spawn(self):
        engine = FakeEngine()
        engine.level.floor = 15
        boss = DM300(200, 200)
        engine.level.entities.append(boss)
        boss.update_boss(0.01, engine)
        return engine, boss

    def test_four_crystals_and_only_the_active_one_is_vulnerable(self):
        engine, boss = self._spawn()
        crystals = [e for e in engine.level.entities if isinstance(e, Crystal)]
        self.assertEqual(len(crystals), 4)
        self.assertEqual(len(boss.crystals), 4)
        self.assertAlmostEqual(boss.damage_multiplier(), 0.0)
        self.assertFalse(boss.crystals[0].shielded)
        self.assertTrue(all(c.shielded for c in boss.crystals[1:]))
        self.assertAlmostEqual(boss.crystals[1].damage_multiplier(), 0.0)

    def test_crystals_unlock_in_order_then_the_core_opens(self):
        engine, boss = self._spawn()
        for index in range(4):
            self.assertFalse(boss.crystals[0].shielded)
            boss.crystals[0].alive = False
            boss.update_boss(0.01, engine)
            self.assertAlmostEqual(boss.damage_multiplier(), 0.0 if index < 3 else 1.0)
        self.assertTrue(boss.crystals_broken)
        self.assertEqual(boss.broken_count, 4)
        self.assertTrue(any("sebezhető" in entry.text for entry in engine.log.entries))

    def test_slams_are_many_small_circles_with_a_long_stun_and_dust(self):
        engine, boss = self._spawn()
        boss.slam_timer = 0.0
        boss.update_boss(0.01, engine)
        self.assertGreaterEqual(len(engine.circles), 5)
        # Every slam is small enough to step out of and stuns for 2-5 seconds.
        for circle in engine.circles:
            self.assertLessEqual(circle.radius, 1.2)
            self.assertEqual(circle.status_key, "stun")
            self.assertTrue(circle.status_guaranteed)
            self.assertGreaterEqual(circle.status_duration, 2.0)
            self.assertLessEqual(circle.status_duration, 5.0)
        self.assertGreaterEqual(len(engine.quakes), len(engine.circles))

    def test_model_is_proportionally_scaled(self):
        _engine, boss = self._spawn()
        self.assertLessEqual(boss.scale, 1.5)
        self.assertLessEqual(boss.radius, 22)


class TestDwarfKing(unittest.TestCase):
    def test_phases_and_ghoul_summons(self):
        engine = FakeEngine()
        engine.level.floor = 20
        king = DwarfKing(200, 200)
        engine.level.entities.append(king)
        king.hp = int(king.max_hp * 0.6)
        king.update_boss(0.01, engine)
        self.assertEqual(king.phase, 2)
        ghouls = [e for e in engine.level.entities
                  if getattr(e, "template_key", "") == "royal_ghoul"]
        self.assertGreaterEqual(len(ghouls), 2)
        king.hp = int(king.max_hp * 0.2)
        king.update_boss(0.01, engine)
        self.assertEqual(king.phase, 3)

    def test_periodic_summons_are_capped(self):
        engine = FakeEngine()
        engine.level.floor = 20
        king = DwarfKing(200, 200)
        engine.level.entities.append(king)
        king.summon_timer = 0.0
        for _ in range(20):
            king.summon_timer = 0.0
            king.update_boss(0.01, engine)
        ghouls = [e for e in engine.level.entities
                  if getattr(e, "template_key", "") == "royal_ghoul"]
        self.assertLessEqual(len(ghouls), 5)


class TestYogDzewa(unittest.TestCase):
    def test_four_thresholds_spawn_four_fists(self):
        engine = FakeEngine()
        engine.level.floor = 26
        yog = YogDzewa(500, 500)
        engine.level.entities.append(yog)
        for ratio in (0.70, 0.45, 0.20, 0.10):
            yog.hp = int(yog.max_hp * ratio)
            yog.check_thresholds(engine)
        self.assertEqual(len(yog.spawned), 4)
        self.assertEqual(len(yog.fists), 4)
        self.assertAlmostEqual(yog.damage_multiplier(), 0.15)

    def test_shield_drops_when_fists_die(self):
        engine = FakeEngine()
        yog = YogDzewa(500, 500)
        engine.level.entities.append(yog)
        yog.hp = int(yog.max_hp * 0.7)
        yog.update_boss(0.01, engine)
        self.assertEqual(len(yog.fists), 1)
        self.assertAlmostEqual(yog.damage_multiplier(), 0.15)
        yog.fists[0].alive = False
        yog.update_boss(0.01, engine)
        self.assertAlmostEqual(yog.damage_multiplier(), 1.0)
        self.assertTrue(any("védtelen" in entry.text for entry in engine.log.entries))

    def test_laser_is_telegraphed(self):
        engine = FakeEngine()
        yog = YogDzewa(500, 500)
        engine.level.entities.append(yog)
        yog.laser_timer = 0.0
        yog.update_boss(0.01, engine)
        self.assertGreaterEqual(len(engine.beams), 1)
        self.assertIn("lézer", engine.beams[0].label.lower())

    def test_fist_patterns(self):
        engine = FakeEngine()
        fist = FistOfEarth(100, 100)
        engine.level.entities.append(fist)
        fist.pattern(engine)
        self.assertEqual(len(engine.circles), 1)
        self.assertIn("földrengés", engine.circles[0].label.lower())


if __name__ == "__main__":
    unittest.main()
