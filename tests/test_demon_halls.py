"""The demon halls of 1.8.0: floor 25, spawners, rippers, evil eyes and gas."""

import math
import unittest

from game.config import TILE
from game.core import alchemy, demon_spawner, mob_brain, traps, wands
from game.core.combat_engine import CombatEngine
from game.core.dungeon_generator import DungeonGenerator
from game.core.combat_log import CombatLog
from game.core.player import Player
from game.core.world import CHASM, FLOOR, make_trap
from game.data.bestiary import make_monster
from game.data.plants import SEED_PREFIX


def scene(floor=22, cls="harcos", seed=3):
    """A real floor turned into one wide, empty hall around the hero."""
    level = DungeonGenerator(seed).generate(floor)
    for ty in range(5, 35):
        for tx in range(5, 45):
            level.tiles[ty][tx] = FLOOR
    for name in ("traps", "items", "chests", "bone_piles", "decor_props", "bookshelves",
                 "vegetation", "statues", "barricades"):
        getattr(level, name).clear()
    level.solid_props = set()
    level.vegetation_blocks = set()
    level.demon_spawn_room = None
    player = Player(20.5 * TILE, 20.5 * TILE, cls)
    player.max_hp = player.hp = 5000
    level.entities[:] = [player]
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    level.update_fov(player.x, player.y, force=True)
    return level, player, engine


def run(engine, seconds, each=None):
    for _ in range(round(seconds / 0.05)):
        if each is not None:
            each()
        engine.update(0.05)


def put(level, key, tx, ty, hp=5000):
    monster = make_monster(key, (tx + 0.5) * TILE, (ty + 0.5) * TILE, level.floor)
    monster.max_hp = monster.hp = hp
    monster.uid = 5000 + len(level.entities)
    monster.provoked = True
    level.entities.append(monster)
    return monster


def hang(level, tx=26, ty=20):
    orb = put(level, "demon_spawner", tx, ty, hp=100)
    orb.immobile = orb.no_ai = orb.gas_immune = True
    orb.uid = demon_spawner.UID
    level.demon_spawn_room = level.rooms[0]
    level.demon_spawn_timer = 12.5
    return orb


def rippers(level):
    return [e for e in level.entities if e.alive and getattr(e, "template_key", "") == "ripper"]


class TestFloor25(unittest.TestCase):
    def test_it_is_built_like_the_floors_above_and_always_has_a_pot(self):
        for seed in (1, 4):
            generator = DungeonGenerator(seed)
            above, level = generator.generate(24), generator.generate(25)
            self.assertEqual((level.w, level.h), (above.w, above.h))
            self.assertGreaterEqual(len(level.rooms), 0.8 * len(above.rooms))
            count = [sum(getattr(e, "team", "") == "enemy" for e in f.entities) for f in (above, level)]
            self.assertLessEqual(count[1], count[0] + 3)
            self.assertEqual(len(alchemy.pots(level)), 1)
            self.assertIn("laboratory", level.special_rooms)
            self.assertIsNone(level.boss)

    def test_every_halls_floor_has_one_orb_in_its_own_room(self):
        generator = DungeonGenerator(2)
        for floor in demon_spawner.FLOORS:
            level = generator.generate(floor)
            orbs = [e for e in level.entities if getattr(e, "template_key", "") == demon_spawner.KEY]
            self.assertEqual(len(orbs), 1, floor)
            tile = (int(orbs[0].x // TILE), int(orbs[0].y // TILE))
            self.assertTrue(level.demon_spawn_room.contains(*tile))
            self.assertNotIn(level.demon_spawn_room, level.special_rooms.values())
        self.assertIsNone(demon_spawner.orb_of(generator.generate(19)))


class TestDemonSpawner(unittest.TestCase):
    def test_a_ripper_every_twelve_to_thirty_two_seconds(self):
        level, player, engine = scene()
        orb = hang(level)
        spot = (orb.x, orb.y)
        run(engine, 12.0)
        self.assertEqual(rippers(level), [])
        for _ in range(12):
            level.demon_spawn_timer = 0.0
            demon_spawner.tick(engine, 0.01)
            self.assertTrue(12.5 <= level.demon_spawn_timer <= 32.5)
        self.assertEqual(len(rippers(level)), level.demon_spawn_limit)
        self.assertEqual((orb.x, orb.y), spot)

    def test_wounds_call_one_demon_below_each_threshold(self):
        level, player, engine = scene()
        orb = hang(level)
        for hp, blow, expected in ((100, 10, 0), (70, 10, 1), (60, 10, 1), (40, 10, 2), (30, 10, 2)):
            orb.hp = hp
            engine.apply_damage(orb, blow, "physical", player)
            self.assertEqual(len(rippers(level)), expected, hp)

    def test_it_bursts_and_leaves_a_greater_healing_potion(self):
        level, player, engine = scene()
        orb = hang(level)
        orb.hp = 5
        engine.apply_damage(orb, 19, "physical", player)
        self.assertFalse(orb.alive)
        drops = [item for item in level.items if item.key == "greater_heal"]
        self.assertEqual(len(drops), 1)
        self.assertLess(math.dist((drops[0].x, drops[0].y), (orb.x, orb.y)), 1.5 * TILE)
        self.assertTrue(any(fx["kind"] == "spawner_burst" for fx in engine.fx))
        self.assertEqual(player.spawners_destroyed, {22})

    def test_each_orb_takes_a_fifth_of_yogs_demons(self):
        level, player, engine = scene()
        for gone in range(6):
            player.spawners_destroyed = set(range(21, 21 + gone))
            self.assertAlmostEqual(demon_spawner.reinforcement_share(player), 1.0 - 0.2 * gone)
        level = DungeonGenerator(1).generate(26)
        player = Player(*level.start, "harcos")
        guards = lambda: sum(getattr(e, "template_key", "") == "demon_guard" for e in level.entities)
        demon_spawner.thin_guards(level, player)
        self.assertEqual(guards(), 4)
        player.spawners_destroyed = set(demon_spawner.FLOORS)
        demon_spawner.thin_guards(level, player)
        self.assertEqual(guards(), 0)
        engine = CombatEngine(level, player, CombatLog(), seed=1)
        for _ in range(60):
            level.boss.minions = []
            level.boss._summon(engine)
        self.assertEqual(rippers(level), [])
        player.spawners_destroyed = set()
        for _ in range(60):
            level.boss.minions = []
            level.boss._summon(engine)
        self.assertTrue(rippers(level))

    def test_the_destroyed_orbs_survive_a_save(self):
        from game.core import save_txt
        from game.game import Game
        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        self.assertNotIn("DEMON_SPAWNERS", save_txt.serialize_game(game))
        game.load_floor(21, intro=False)
        orb = demon_spawner.orb_of(game.level)
        orb.hp = 1
        game.engine.apply_damage(orb, 19, "physical", game.player)
        text = save_txt.serialize_game(game)
        self.assertIn("DEMON_SPAWNERS=21", text)
        data = save_txt.parse_save(text)
        self.assertEqual(data.warnings, [])
        save_txt.apply_save(game, data)
        self.assertEqual(game.player.spawners_destroyed, {21})
        self.assertIsNone(demon_spawner.orb_of(game.level))


class TestRipper(unittest.TestCase):
    def test_it_leaps_within_three_seconds_and_the_wound_bleeds_for_twelve(self):
        level, player, engine = scene()
        demon = put(level, "ripper", 24, 20)
        seen = []
        for _ in range(60):
            engine.update(0.05)
            seen += [fx for fx in engine.fx if fx["kind"] == "leap_mark"]
            if player.statuses.has("bleed"):
                break
        self.assertTrue(seen)
        self.assertLess(math.dist((seen[0]["x"], seen[0]["y"]), (player.x, player.y)), TILE)
        self.assertGreater(player.statuses.get("bleed").remaining, 11.0)
        self.assertLess(demon.distance_to(player), 1.5 * TILE)

    def test_whoever_leaves_the_cross_is_not_hit(self):
        level, player, engine = scene()
        demon = put(level, "ripper", 24, 20)
        for _ in range(60):
            engine.update(0.05)
            if any(fx["kind"] == "leap_mark" for fx in engine.fx):
                break
        player.y += 4 * TILE
        run(engine, 1.3)
        self.assertFalse(player.statuses.has("bleed"))
        self.assertTrue(demon.alive)

    def test_it_jumps_into_a_chasm_after_a_running_hero(self):
        level, player, engine = scene()
        for ty in range(22, 30):
            for tx in range(15, 26):
                level.tiles[ty][tx] = CHASM
        demon = put(level, "ripper", 20, 17)
        engine.update(0.05)
        engine.hero_trail = ((player.x, player.y), (0.0, 5.0 * TILE))
        mob_brain._leap(engine, demon, player)
        run(engine, 1.4)
        self.assertFalse(demon.alive)
        self.assertEqual(level.tile_at_px(demon.x, demon.y), CHASM)


class TestEvilEye(unittest.TestCase):
    def test_it_charges_before_the_ray(self):
        level, player, engine = scene()
        eye = put(level, "evil_eye", 24, 20)
        spot = (eye.x, eye.y)
        for _ in range(40):
            engine.update(0.05)
            if engine.beams:
                break
        self.assertIsNotNone(eye.gathering)
        self.assertEqual(eye.attack_anim_kind, "ranged")
        run(engine, 1.2)
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual((eye.x, eye.y), spot)
        run(engine, 0.6)
        self.assertLess(player.hp, player.max_hp)
        self.assertIsNone(eye.gathering)

    def test_a_dead_eye_never_fires(self):
        level, player, engine = scene()
        eye = put(level, "evil_eye", 24, 20)
        for _ in range(40):
            engine.update(0.05)
            if engine.beams:
                break
        engine.apply_damage(eye, 99999, "physical", player)
        run(engine, 2.0)
        self.assertEqual(player.hp, player.max_hp)

    def test_it_leaves_a_helpful_seed_or_two_dewdrops(self):
        level, player, engine = scene()
        seeds = dews = 0
        for _ in range(300):
            level.items.clear()
            level.floor_dewdrops.clear()
            mob_brain._eye_loot(engine, make_monster("evil_eye", player.x + 3 * TILE, player.y, 22))
            if level.items:
                self.assertIn(level.items[0].key.removeprefix(SEED_PREFIX), mob_brain.KIND_SEEDS)
                self.assertEqual(level.floor_dewdrops, [])
                seeds += 1
            else:
                self.assertEqual(len(level.floor_dewdrops), 2)
                dews += 1
        self.assertAlmostEqual(seeds / (seeds + dews), 0.67, delta=0.09)


class TestGas(unittest.TestCase):
    def test_the_paralysing_trap_stuns_and_lets_the_hero_out_again(self):
        level, player, engine = scene()
        trap = make_trap("confusion_gas", player.x, player.y)
        level.traps.append(trap)
        traps.spring(engine, trap, player)
        self.assertTrue(player.statuses.stunned)
        run(engine, 2.5)
        self.assertTrue(player.statuses.stunned)
        run(engine, 1.5)
        self.assertFalse(player.statuses.stunned)
        self.assertEqual(player.hp, player.max_hp)

    def test_the_corrosion_wand_shoots_a_widening_lane(self):
        level, player, engine = scene(cls="varazslo")
        foe = put(level, "golem", 25, 20)
        foe.attack = None
        wands.Zap(engine, player, "wand_corrosion", 2, (foe.x, foe.y)).run()
        gas = engine.ground_effects[-1]
        first = len(gas["tiles"])
        self.assertTrue({(x, 20) for x in range(20, 26)} <= set(gas["tiles"]))
        run(engine, 3.0)
        self.assertGreater(len(gas["tiles"]), 2 * first)
        self.assertLess(foe.hp, foe.max_hp)

    def test_no_wall_lets_the_lane_through(self):
        level, player, engine = scene(cls="varazslo")
        for ty in range(5, 35):
            level.tiles[ty][23] = 0
        wands.Zap(engine, player, "wand_corrosion", 9, (30 * TILE, player.y)).run()
        run(engine, 3.0)
        self.assertTrue(all(tx < 23 for tx, _ty in engine.ground_effects[-1]["tiles"]))


class TestWandInHand(unittest.TestCase):
    def test_the_weapon_is_back_after_the_shot_and_on_the_next_floor(self):
        level, player, engine = scene()
        self.assertIsNone(wands.in_hand(engine, player))
        player.zapping, player.zap_time, engine.time = "wand_regrowth", 50.0, 50.2
        self.assertEqual(wands.in_hand(engine, player), "wand_regrowth")
        engine.time = 50.7
        self.assertIsNone(wands.in_hand(engine, player))
        engine.time = 0.1                   # the clock starts anew on every floor
        self.assertIsNone(wands.in_hand(engine, player))


if __name__ == "__main__":
    unittest.main()
