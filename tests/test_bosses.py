"""Boss state machine tests using a lightweight fake engine."""

import random
import unittest
from types import SimpleNamespace

from game.bosses.dm300 import DM300, Crystal, Pylon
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

    def can_stand(self, x, y, radius=8):
        return True

    def open_hall(self):
        self.has_los = lambda a, b: True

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
                                 color=kwargs.get("color"),
                                 damage_type=kwargs.get("damage_type", "physical"),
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

    def spawn_near(self, key, x, y, radius_tiles=2.0, elite=False, **kwargs):
        monster = make_monster(key, x + radius_tiles * 4, y + radius_tiles * 4,
                               self.level.floor)
        self.level.entities.append(monster)
        return monster

    def spawn_monster(self, key, x, y, **kwargs):
        monster = make_monster(key, x, y, self.level.floor)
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
    def _spawn(self, x=200, y=200):
        engine = FakeEngine()
        engine.level.floor = 15
        engine.ground_effects = []
        boss = DM300(x, y)
        engine.level.entities.append(boss)
        boss.update_boss(0.01, engine)
        return engine, boss

    def _awake(self, x=200, y=200):
        engine, boss = self._spawn(x, y)
        boss._wake(engine, boss.crystal_order[0])
        return engine, boss

    def test_base_stats_tags_and_four_sequential_thresholds(self):
        _engine, boss = self._spawn()
        self.assertEqual(boss.max_hp, 300)
        self.assertEqual(boss.hp, 300)
        self.assertEqual(boss.xp, 30)
        self.assertEqual(boss.evasion, 15)
        self.assertEqual(boss.accuracy, 20)
        self.assertEqual(boss.armor, 0)
        self.assertEqual((boss.attack.dice.count, boss.attack.dice.sides,
                          boss.attack.dice.bonus), (2, 6, 13))  # 15-25
        self.assertEqual(boss.tags, ("Boss", "Inorganic", "Large"))
        self.assertAlmostEqual(boss.speed, 1.0)
        # Sight-gated dormant state + four blue crystals: untouchable until
        # a blue crystal enters the hero's FOV/LOS.
        self.assertTrue(boss.dormant)
        self.assertAlmostEqual(boss.damage_multiplier(), 0.0)
        self.assertTrue(boss.invulnerable)
        self.assertEqual(boss.clamp_damage(999), 0)
        _engine, boss = self._awake()
        self.assertAlmostEqual(boss.damage_multiplier(), 1.0)
        self.assertFalse(boss.invulnerable)
        self.assertEqual(boss.thresholds, (240, 180, 120, 60))
        self.assertEqual(len(boss.crystals), 4)
        self.assertEqual(boss.remaining_crystals, 4)

    def test_badder_bosses_400_hp_and_80_hp_crystal(self):
        from game import config as game_config
        old = game_config.BADDER_BOSSES
        game_config.BADDER_BOSSES = True
        try:
            boss = DM300(200, 200)
            crystal = Crystal(200, 200)
        finally:
            game_config.BADDER_BOSSES = old
        self.assertEqual(boss.max_hp, 400)
        self.assertEqual(boss.thresholds, (320, 240, 160, 80))
        self.assertEqual(crystal.max_hp, 80)

    def test_dormant_boss_never_attacks_until_awake(self):
        engine, boss = self._spawn(300, 300)
        engine.player.x, engine.player.y = 300, 300
        boss.rockfall_timer = 0.0
        for _ in range(20):
            boss.update_boss(0.05, engine)
        self.assertTrue(boss.dormant)
        self.assertEqual(engine.circles, [])
        self.assertEqual(engine.hazards, [])
        self.assertFalse(getattr(engine, "boss_encounter_started", False))

    def test_crystals_are_inanimate_and_never_evade_or_move(self):
        engine, boss = self._awake()
        crystal = boss.crystal_order[0]
        self.assertIsInstance(crystal, Crystal)
        self.assertTrue(crystal.inanimate)
        self.assertFalse(crystal.can_evade)
        self.assertFalse(crystal.can_be_displaced)
        self.assertEqual(crystal.evasion, 0)
        self.assertFalse(crystal.knockback())
        self.assertFalse(crystal.displace())
        x, y = crystal.x, crystal.y
        crystal.set_active(True)
        self.assertEqual(crystal.clamp_damage(99), 15)
        crystal.take_damage(15)
        self.assertEqual((crystal.x, crystal.y), (x, y))
        self.assertEqual(crystal.hp, crystal.max_hp - 15)

    def test_shielded_phases_expose_one_crystal_at_a_time(self):
        engine, boss = self._awake()
        boss.hp = boss.thresholds[0]
        boss.update_boss(0.01, engine)
        self.assertTrue(boss.supercharged)
        self.assertTrue(boss.invulnerable)
        self.assertAlmostEqual(boss.damage_multiplier(), 0.0)
        self.assertEqual(boss.clamp_damage(999), 0)
        crystal = boss.active_crystal
        self.assertIs(crystal, boss.crystal_order[0])
        self.assertFalse(crystal.shielded)
        self.assertTrue(all(c.shielded for c in boss.crystal_order[1:]))
        # A shielded crystal takes exactly zero damage.
        self.assertEqual(boss.crystal_order[1].take_damage(99), 0)
        self.assertEqual(boss.crystal_order[1].hp, boss.crystal_order[1].max_hp)
        self.assertEqual(crystal.clamp_damage(99), 15)
        # Destroy the active crystal -> vulnerable again, next phase ready.
        crystal.alive = False
        boss.update_boss(0.01, engine)
        self.assertFalse(boss.supercharged)
        self.assertFalse(boss.invulnerable)
        self.assertEqual(boss.phase, 2)
        self.assertEqual(boss.crystal_phase_index, 1)
        self.assertEqual(boss.remaining_crystals, 3)
        self.assertAlmostEqual(boss.speed, 1.1)     # +10% per crystal
        # Each further threshold exposes the next crystal in sequence.
        for index in (1, 2, 3):
            boss.hp = boss.thresholds[index]
            boss.update_boss(0.01, engine)
            self.assertTrue(boss.supercharged)
            self.assertIs(boss.active_crystal, boss.crystal_order[index])
            boss.active_crystal.alive = False
            boss.update_boss(0.01, engine)
            self.assertEqual(boss.crystal_phase_index, index + 1)
        self.assertEqual(boss.remaining_crystals, 0)
        self.assertEqual(boss.supercharge_index, 4)
        self.assertAlmostEqual(boss.damage_multiplier(), 1.0)

    def test_charge_and_crystal_strike_lock_pursuit(self):
        engine, boss = self._awake(300, 300)
        engine.level.open_hall()
        engine.player.x, engine.player.y = 300, 300
        boss.hp = boss.thresholds[0]
        boss.update_boss(0.01, engine)
        self.assertTrue(boss.charging)
        self.assertTrue(boss.immobile)
        for _ in range(80):
            boss.update_boss(0.05, engine)
        self.assertFalse(boss.charging)
        self.assertTrue(boss.ready_to_pursue)
        # Charged: the hunt starts by itself, shield or not.
        self.assertTrue(boss.supercharged)
        self.assertTrue(boss.pursuing)
        self.assertFalse(boss.immobile)
        self.assertGreaterEqual(boss.speed, 2.0)
        engine.player.x, engine.player.y = 420, 300
        boss.on_crystal_struck(engine, boss.active_crystal, engine.player)
        boss.update_boss(0.05, engine)
        self.assertTrue(boss.pursuing)
        self.assertEqual(boss.pursuit_target, (420, 300))

    def test_toxic_cloud_spawns_a_ten_second_expanding_cloud(self):
        engine, boss = self._awake(300, 300)
        engine.player.x, engine.player.y = 300, 300
        cloud = boss._toxic_cloud(engine)
        self.assertIsNotNone(cloud)
        self.assertEqual(cloud["kind"], "toxic_cloud")
        self.assertAlmostEqual(cloud["life"], 10.0)
        self.assertEqual(cloud["stages"], (1, 2, 3, 4, 5))
        self.assertAlmostEqual(cloud["stage_seconds"], 2.0)
        self.assertEqual(cloud["tick_damage"], 4)
        self.assertIn(cloud, engine.ground_effects)

    def test_supercharge_disables_normal_abilities(self):
        engine, boss = self._awake(300, 300)
        engine.player.x, engine.player.y = 300, 300
        boss.hp = boss.thresholds[0]
        boss.update_boss(0.01, engine)
        boss.rockfall_timer = 0.0
        engine.circles.clear()
        engine.hazards.clear()
        engine.ground_effects.clear()
        boss.update_boss(0.01, engine)
        self.assertEqual(engine.circles, [])
        self.assertEqual(engine.hazards, [])
        self.assertEqual(engine.ground_effects, [])

    def test_model_is_proportionally_scaled(self):
        _engine, boss = self._spawn()
        self.assertLessEqual(boss.scale, 1.5)
        self.assertLessEqual(boss.radius, 22)


class TestDwarfKing(unittest.TestCase):
    KINDS = ("royal_ghoul", "dwarf_monk", "dwarf_warlock")

    def _court(self, hp_ratio=1.0):
        engine = FakeEngine()
        engine.level.floor = 20
        king = DwarfKing(200, 200)
        engine.level.entities.append(king)
        king.hp = int(king.max_hp * hp_ratio)
        engine.level.open_hall()
        return engine, king

    def _count(self, engine):
        keys = [getattr(e, "template_key", "") for e in engine.level.entities]
        return tuple(keys.count(kind) for kind in self.KINDS)

    def test_rosters_change_with_the_phase(self):
        for ratio, expected in ((1.0, (4, 0, 0)), (0.6, (3, 1, 0)),
                                (0.4, (2, 1, 1))):
            with self.subTest(hp=ratio):
                engine, king = self._court(ratio)
                for _ in range(400):
                    king.update_boss(0.05, engine)
                self.assertEqual(self._count(engine), expected)

    def test_last_phase_calls_one_random_minion_every_7_5_seconds(self):
        engine, king = self._court(0.2)
        for _ in range(6):
            king.update_boss(0.05, engine)
        self.assertEqual(king.phase, 4)
        kinds, times, time = set(), [], 0.0
        for _ in range(4000):
            before = len(king.summon_omens)
            king.update_boss(0.05, engine)
            time += 0.05
            if len(king.summon_omens) > before:
                times.append(time)
                kinds.add(king.summon_omens[-1]["key"])
            engine.level.entities[:] = [king]      # the hero clears the hall
        self.assertEqual(kinds, set(self.KINDS))
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertTrue(all(abs(gap - 7.5) < 0.11 for gap in gaps), gaps)

    def test_every_minion_is_announced_two_seconds_ahead(self):
        engine, king = self._court()
        king.update_boss(0.01, engine)
        self.assertEqual(self._count(engine), (0, 0, 0))
        while not king.summon_omens:
            king.update_boss(0.05, engine)
        omen = king.summon_omens[0]
        for _ in range(38):
            king.update_boss(0.05, engine)
        self.assertEqual(self._count(engine), (0, 0, 0))
        for _ in range(4):
            king.update_boss(0.05, engine)
        ghoul = engine.level.entities[-1]
        self.assertEqual((ghoul.template_key, ghoul.x, ghoul.y),
                         (omen["key"], omen["x"], omen["y"]))

    def test_never_more_than_four_minions_including_omens(self):
        for ratio in (1.0, 0.6, 0.4, 0.2):
            engine, king = self._court(ratio)
            for _ in range(800):
                king.summon_timer = min(king.summon_timer, 0.2)
                king.update_boss(0.05, engine)
                self.assertLessEqual(sum(self._count(engine))
                                     + len(king.summon_omens), 4)
                self.assertLessEqual(len(king.life_links), 2)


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
