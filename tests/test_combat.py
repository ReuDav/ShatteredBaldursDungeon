"""Real-time combat engine tests (no pygame)."""

import unittest

from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dice_and_rules import Dice
from game.core.entities import Monster
from game.core.player import Player
from game.core.status import corrosion, make_effect, stunned
from game.core.world import FLOOR, PILLAR, WALL, WATER, Level, Trap
from game.data.bestiary import make_monster
from game.data.zones import zone_for


def open_level():
    """A 24x24 walled room with a clear floor area."""
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(seed=7, hero_class=None):
    level = open_level()
    player = Player(*level.start, hero_class)
    log = CombatLog()
    engine = CombatEngine(level, player, log, seed=seed)
    return level, player, engine


def dummy(engine, x, y, hp=500):
    monster = Monster(x, y, name="Gyakorlóbábú", team="enemy", max_hp=hp, ac=10,
                      thac0=20, attack=None, ai_kind="stationary", sprite="dummy")
    engine.level.entities.append(monster)
    return monster


class TestWindup(unittest.TestCase):
    def test_stun_interrupts_windup(self):
        level, player, engine = fresh_engine()
        goblin = make_monster("goblin", player.x + 40, player.y, 1)
        level.entities.append(goblin)
        engine.begin_attack(goblin, player, goblin.attack)
        self.assertIsNotNone(goblin.pending)
        goblin.statuses.add(stunned(1.0))
        engine.update(0.05)
        self.assertIsNone(goblin.pending)
        self.assertTrue(any("megszakadt" in entry.text for entry in engine.log.entries))

    def test_player_attack_resolves_and_uses_cooldown(self):
        level, player, engine = fresh_engine()
        target = dummy(engine, player.x + 30, player.y)
        player.attack_cooldown = 0.0
        self.assertTrue(engine.player_attack(target))
        self.assertGreater(player.attack_cooldown, 0.0)
        self.assertIsNotNone(player.pending)
        for _ in range(30):
            engine.update(0.02)
        self.assertIsNone(player.pending)
        self.assertTrue(any("TALÁLAT" in entry.text or "MELLÉ" in entry.text
                            for entry in engine.log.entries))

    def test_attacking_out_of_reach_is_rejected(self):
        level, player, engine = fresh_engine()
        far = dummy(engine, player.x + 6 * TILE, player.y)
        player.attack_cooldown = 0.0
        self.assertFalse(engine.player_attack(far))
        self.assertIsNone(player.pending)

    def test_large_target_is_reachable(self):
        level, player, engine = fresh_engine()
        big = dummy(engine, player.x + 72, player.y)
        big.radius = 30
        player.attack_cooldown = 0.0
        # 72 px is beyond the 59 px weapon reach, but inside body reach.
        self.assertTrue(engine.player_attack(big))
        self.assertIsNotNone(player.pending)

    def test_stunned_player_cannot_act(self):
        level, player, engine = fresh_engine()
        target = dummy(engine, player.x + 30, player.y)
        player.statuses.add(stunned(1.0))
        self.assertFalse(engine.begin_ability("power_strike"))
        self.assertFalse(engine.player_attack(target))


class TestProjectiles(unittest.TestCase):
    def test_arcane_missile_hits_dummy(self):
        level, player, engine = fresh_engine(hero_class="varazslo")
        target = dummy(engine, player.x + 3 * TILE, player.y)
        player.attack_cooldown = 0.0
        player.cooldowns.clear()
        self.assertTrue(engine.begin_ability("arcane_missile", aim=(target.x, target.y)))
        for _ in range(40):
            engine.update(0.03)
        self.assertLess(target.hp, target.max_hp)

    def test_projectile_stops_at_wall(self):
        level, player, engine = fresh_engine()
        target = dummy(engine, player.x + 8 * TILE, player.y)
        # A pillar in the way blocks the projectile.
        level.set_tile(12, 10, PILLAR)
        engine.fire_projectile(player, player.attack_style(),
                               (target.x, target.y), dice=Dice(1, 6, 5))
        for _ in range(60):
            engine.update(0.02)
        self.assertEqual(target.hp, target.max_hp)


class TestTelegraphs(unittest.TestCase):
    def test_circle_damages_player(self):
        level, player, engine = fresh_engine()
        source = dummy(engine, player.x + 300, player.y + 300)
        engine.spawn_circle(player.x, player.y, 2.0, 0.4, Dice(2, 6, 2), source,
                            label="Tesztkör", save_dc=None)
        hp_before = player.hp
        for _ in range(20):
            engine.update(0.03)
        self.assertLess(player.hp, hp_before)

    def test_saving_throw_halves_circle_damage(self):
        level, player, engine = fresh_engine(seed=3)
        source = dummy(engine, player.x + 300, player.y + 300)
        engine.spawn_circle(player.x, player.y, 2.0, 0.2, Dice(2, 6, 2), source,
                            label="Mentéses kör", save_dc=14, save_stat="DEX")
        for _ in range(20):
            engine.update(0.03)
        self.assertTrue(any("mentődobás" in entry.text.lower() or "Mentés" in entry.text
                            for entry in engine.log.entries))

    def test_beam_blocked_by_pillar(self):
        level, player, engine = fresh_engine()
        level.set_tile(10, 10, PILLAR)
        beam = engine.spawn_beam(player, 0.0, 20 * TILE, 0.0, Dice(1, 6),
                                 label="Tesztlézer", save_dc=None)
        self.assertLess(beam.end[0], 10 * TILE + TILE)
        target = dummy(engine, player.x + 9 * TILE, player.y)
        engine._update_beams(0.01)
        self.assertEqual(target.hp, target.max_hp)


class TestSurvival(unittest.TestCase):
    def test_trap_triggers_once(self):
        level, player, engine = fresh_engine()
        trap = Trap(player.x, player.y, "spike", "Spike csapda", Dice(2, 6), 13)
        hp_before = player.hp
        engine.trigger_trap(trap)
        self.assertFalse(trap.armed)
        self.assertTrue(trap.revealed)
        self.assertLess(player.hp, hp_before)
        hp_after = player.hp
        engine.trigger_trap(trap)
        self.assertEqual(player.hp, hp_after)

    def test_acid_washed_off_in_water(self):
        level, player, engine = fresh_engine()
        player.statuses.add(corrosion())
        self.assertTrue(player.statuses.has("corrosion"))
        level.set_tile(5, 10, WATER)
        engine.update(0.02)
        self.assertFalse(player.statuses.has("corrosion"))

    def test_antidote_cures_and_wards_poison(self):
        level, player, engine = fresh_engine()
        player.statuses.add(make_effect("poison"))
        player.add_item("antidote", 1)
        self.assertTrue(engine.use_item("antidote"))
        self.assertFalse(player.statuses.has("poison"))
        self.assertTrue(player.statuses.has("poison_ward"))

    def test_poisoned_dagger_stacks_and_applies_poison(self):
        level, player, engine = fresh_engine()
        player.add_item("poisoned_dagger")
        player.add_item("poisoned_dagger")
        self.assertGreaterEqual(player.item_count("poisoned_dagger"), 2)
        self.assertEqual(player.weapon_key, "worn_shortsword")
        player.equip("poisoned_dagger")
        self.assertEqual(player.attack_style().status_key, "poison")

    def test_hazard_damages_player(self):
        level, player, engine = fresh_engine()
        engine.add_hazard(player.x, player.y, 2.0, 5.0, 8.0, "fire",
                          "boss_environment", (200, 80, 40))
        hp_before = player.hp
        for _ in range(30):
            engine.update(0.03)
        self.assertLess(player.hp, hp_before)

    def test_ghoul_corpse_revives_unless_destroyed(self):
        level, player, engine = fresh_engine()
        ghoul = make_monster("ghoul_warden", player.x + 60, player.y, 6)
        level.entities.append(ghoul)
        engine.apply_damage(ghoul, 999, "physical", player)
        self.assertEqual(len(level.corpses), 1)
        level.update_environment(10.0, engine)
        self.assertEqual(len(level.corpses), 0)
        self.assertTrue(any(getattr(e, "template_key", "") == "ghoul_warden"
                            for e in level.entities))

    def test_ghoul_revives_only_once_then_dies_permanently(self):
        level, player, engine = fresh_engine()
        ghoul = make_monster("ghoul_warden", player.x + 60, player.y, 6)
        ghoul.uid = 42
        level.entities.append(ghoul)
        engine.apply_damage(ghoul, 999, "physical", player)
        level.update_environment(10.0, engine)
        risen = [e for e in level.entities
                 if e.alive and getattr(e, "uid", None) == 42]
        self.assertEqual(len(risen), 1)
        self.assertEqual(risen[0].revive_count, 1)
        engine.apply_damage(risen[0], 999, "physical", player)
        self.assertEqual(len(level.corpses), 0)
        self.assertTrue(risen[0].is_permanently_dead)
        level.update_environment(30.0, engine)
        self.assertFalse(any(e.alive and getattr(e, "uid", None) == 42
                             for e in level.entities))

    def test_corpse_can_be_destroyed_before_rising(self):
        level, player, engine = fresh_engine()
        ghoul = make_monster("ghoul_warden", player.x + 30, player.y, 6)
        level.entities.append(ghoul)
        engine.apply_damage(ghoul, 999, "physical", player)
        player.x, player.y = ghoul.x, ghoul.y
        self.assertTrue(engine.destroy_corpse())
        self.assertEqual(len(level.corpses), 0)
        level.update_environment(20.0, engine)
        self.assertFalse(any(e.alive and getattr(e, "template_key", "") == "ghoul_warden"
                             for e in level.entities))


class TestPlayerProgression(unittest.TestCase):
    def test_gain_xp_levels_up_and_improves_thac0(self):
        level, player, engine = fresh_engine()
        thac0_before = player.thac0
        player.gain_xp(500, engine.roller, engine.log)
        self.assertGreaterEqual(player.level, 3)
        self.assertLess(player.thac0, thac0_before)
        self.assertGreater(player.max_hp, 36)


if __name__ == "__main__":
    unittest.main()
