"""What each of the 31 traps does, in an open 24x24 room."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core import traps  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.world import FLOOR, WALL, WATER, Level, Room, make_trap  # noqa: E402
from game.data.items import is_cursed  # noqa: E402
from game.data.traps import TRAP_KEYS, trap_damage  # noqa: E402
from game.data.zones import zone_for  # noqa: E402


def scene(floor=12, seed=7):
    tiles = [[FLOOR if 1 <= x <= 30 and 1 <= y <= 22 else WALL for x in range(32)]
             for y in range(24)]
    rooms = [Room(6, 6, 9, 9), Room(20, 14, 9, 7), Room(20, 2, 9, 7)]
    level = Level(floor, zone_for(floor), tiles, rooms, (3 * TILE, 3 * TILE),
                  (28 * TILE, 20 * TILE), 1)
    player = Player(10.5 * TILE, 10.5 * TILE)
    player.max_hp = player.hp = 400
    player.flat_dr, player.resist_pct = 0, 0.0
    level.entities.append(player)
    return level, player, CombatEngine(level, player, CombatLog(), seed=seed)


def dummy(engine, tx, ty, hp=500):
    monster = Monster((tx + 0.5) * TILE, (ty + 0.5) * TILE, name="Báb", team="enemy",
                      max_hp=hp, ac=10, thac0=20, attack=None, ai_kind="stationary",
                      sprite="dummy")
    engine.level.entities.append(monster)
    return monster


def spring(key, engine):
    trap = make_trap(key, engine.player.x, engine.player.y)
    engine.level.traps.append(trap)
    engine.trigger_trap(trap)
    return trap


def pass_time(engine, seconds):
    for _ in range(int(round(seconds * 10))):
        engine.time += 0.1
        engine._update_ground_effects(0.1)


class TestTrapEffects(unittest.TestCase):
    def test_every_trap_springs_on_every_region_without_a_save(self):
        for floor in (2, 7, 12, 17, 22):
            for key in TRAP_KEYS:
                with self.subTest(key=key, floor=floor):
                    level, player, engine = scene(floor)
                    trap = spring(key, engine)
                    self.assertFalse(trap.armed)
                    pass_time(engine, 3.0)
                    self.assertFalse(any("Mentés" in e.text for e in engine.log.entries))

    def test_darts_hit_whoever_stands_on_the_plate(self):
        for key in ("worn_dart", "poison_dart"):
            level, player, engine = scene()
            spring(key, engine)
            low, high = trap_damage(key, 12)
            self.assertTrue(low <= 400 - player.hp <= high, key)
            self.assertEqual(player.statuses.has("poison"), key == "poison_dart")

    def test_armour_takes_its_share_of_a_dart(self):
        level, player, engine = scene()
        player.flat_dr = 100
        spring("worn_dart", engine)
        self.assertEqual(player.hp, 400)

    def test_disintegration_and_grim(self):
        level, player, engine = scene(17)
        spring("disintegration", engine)
        low, high = trap_damage("disintegration", 17)
        self.assertTrue(low <= 400 - player.hp <= high)
        level, player, engine = scene(22)
        spring("grim", engine)
        self.assertEqual(player.hp, 40)         # never more than 90 % of a hero

    def test_grim_kills_a_monster_outright(self):
        level, player, engine = scene(22)
        monster = dummy(engine, 12, 10)
        trap = make_trap("grim", monster.x, monster.y)
        engine.trigger_trap(trap, monster)
        self.assertFalse(monster.alive)
        self.assertEqual(player.hp, 400)

    def test_gas_spreads_hurts_and_thins_out(self):
        level, player, engine = scene()
        spring("toxic_gas", engine)
        field = engine.ground_effects[-1]
        start = len(field["cells"])
        pass_time(engine, 4.0)
        self.assertGreater(len(field["cells"]), start)
        self.assertLess(player.hp, 400)
        self.assertTrue(all(level.tile(*spot) == FLOOR for spot in field["cells"]))
        pass_time(engine, 80.0)
        self.assertEqual(engine.ground_effects, [])

    def test_corrosive_gas_bites_harder_every_second(self):
        level, player, engine = scene()
        spring("corrosive_gas", engine)
        lost = []
        for _ in range(4):
            before = player.hp
            pass_time(engine, 1.0)
            lost.append(before - player.hp)
        self.assertGreater(lost[-1], lost[0])

    def test_confusion_gas_only_confuses(self):
        level, player, engine = scene()
        spring("confusion_gas", engine)
        pass_time(engine, 2.0)
        self.assertTrue(player.statuses.has("confusion"))
        self.assertEqual(player.hp, 400)

    def test_cold_slows_first_and_freezes_who_stays(self):
        level, player, engine = scene()
        spring("frost", engine)
        self.assertTrue(player.statuses.has("chill"))
        self.assertFalse(player.statuses.has("freeze"))
        pass_time(engine, 3.0)
        self.assertTrue(player.statuses.has("freeze"))
        self.assertLessEqual(player.statuses.get("freeze").remaining, 5.0)

    def test_lightning_reaches_farther_through_water(self):
        level, player, engine = scene()
        for x in range(12, 17):
            level.tiles[10][x] = WATER
        far = dummy(engine, 16, 10)
        spring("shocking", engine)
        pass_time(engine, 3.0)
        self.assertTrue(player.statuses.has("stun"))
        self.assertTrue(far.statuses.has("stun"))

    def test_fire_burns_and_water_protects(self):
        level, player, engine = scene()
        spring("blazing", engine)
        self.assertTrue(player.statuses.has("burn"))
        level, player, engine = scene()
        level.tiles[10][10] = WATER
        spring("blazing", engine)
        self.assertFalse(player.statuses.has("burn"))

    def test_jaws_bleed_cripple_and_open_again(self):
        level, player, engine = scene()
        trap = spring("gripping", engine)
        self.assertTrue(player.statuses.has("bleed") and player.statuses.has("cripple"))
        trap.trigger_anim = 0.0
        traps.rearm(engine, trap)
        self.assertFalse(trap.armed)            # still standing in it
        player.x += 3 * TILE
        traps.rearm(engine, trap)
        self.assertTrue(trap.armed)
        self.assertFalse(spring("worn_dart", engine).waiting)

    def test_gateway_always_leads_to_the_same_place(self):
        level, player, engine = scene()
        trap = spring("gateway", engine)
        self.assertIsNotNone(trap.gate)
        self.assertEqual((int(player.x // TILE), int(player.y // TILE)), trap.gate)
        gate = trap.gate
        player.x, player.y = trap.x, trap.y
        trap.armed = True
        engine.trigger_trap(trap)
        self.assertEqual(trap.gate, gate)
        self.assertLess(abs(player.x / TILE - gate[0] - 0.5), 1.5)

    def test_warping_wipes_the_map(self):
        level, player, engine = scene()
        level.explored.update((x, y) for x in range(32) for y in range(24))
        spring("warping", engine)
        self.assertLess(len(level.explored), 32 * 24)

    def test_pitfall_leaves_a_second_to_jump_clear(self):
        level, player, engine = scene()
        spring("pitfall", engine)
        self.assertFalse(engine.hero_fall)
        player.x += 4 * TILE
        pass_time(engine, 3.0)
        self.assertFalse(engine.hero_fall)
        level, player, engine = scene()
        spring("pitfall", engine)
        pass_time(engine, 3.0)
        self.assertTrue(engine.hero_fall)

    def test_rockfall_hits_the_whole_room_and_nobody_outside(self):
        level, player, engine = scene()
        inside, outside = dummy(engine, 7, 7), dummy(engine, 25, 17)
        spring("rockfall", engine)
        self.assertLess(inside.hp, 500)
        self.assertTrue(inside.statuses.has("stun"))
        self.assertEqual(outside.hp, 500)

    def test_disarming_throws_the_weapon_far_away(self):
        level, player, engine = scene()
        key = player.weapon_key
        spring("disarming", engine)
        self.assertNotEqual(player.weapon_key, key)
        item = next(item for item in level.items if item.key == key)
        self.assertIn((int(item.x // TILE), int(item.y // TILE)), level.explored)

    def test_cursing_weakening_and_ooze(self):
        level, player, engine = scene()
        spring("cursing", engine)
        self.assertTrue(is_cursed(player.weapon_key) or is_cursed(player.armor_key))
        spring("weakening", engine)
        self.assertAlmostEqual(player.statuses.get("weaken").remaining, 60.0)
        spring("ooze", engine)
        self.assertAlmostEqual(player.statuses.get("corrosion").remaining, 20.0)

    def test_summons_come_in_the_right_numbers(self):
        for key, low, high in (("summoning", 1, 3), ("distortion", 3, 5)):
            seen = set()
            for seed in range(12):
                level, player, engine = scene(17, seed)
                spring(key, engine)
                seen.add(sum(e.team == "enemy" for e in level.entities))
            self.assertTrue(seen <= set(range(low, high + 1)), (key, seen))
            self.assertGreater(len(seen), 1, key)

    def test_guardians_grow_in_number(self):
        for floor, count in ((12, 1), (17, 2), (22, 3)):
            level, player, engine = scene(floor)
            spring("guardian", engine)
            self.assertEqual(sum(e.name == "Kőőr" for e in level.entities), count, floor)

    def test_sheep_block_the_way_and_leave_after_six_seconds(self):
        from game.core import wands
        level, player, engine = scene()
        spring("flock", engine)
        self.assertEqual(sum(e.sprite == "sheep" for e in level.entities if e.alive), 9)
        self.assertEqual(player.hp, 400)
        engine.time += 6.1
        wands.update(engine, 0.1)
        self.assertFalse(any(e.sprite == "sheep" and e.alive for e in level.entities))

    def test_geyser_pushes_and_puts_out_the_fire(self):
        from game.core.status import make_effect
        level, player, engine = scene()
        player.statuses.add(make_effect("burn"))
        x, y = player.x, player.y
        spring("geyser", engine)
        self.assertFalse(player.statuses.has("burn"))
        self.assertGreater(abs(player.x - x) + abs(player.y - y), TILE)


if __name__ == "__main__":
    unittest.main()
