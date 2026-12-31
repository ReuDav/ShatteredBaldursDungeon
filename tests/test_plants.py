"""Plants and seeds: SPD's rules for growing, treading, burning and dropping."""
import os
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game.config import TILE
from game.core import plants, wands
from game.core.dungeon_generator import DungeonGenerator
from game.core.save_txt import load_game_file, save_game
from game.core.status import make_effect
from game.core.world import CHASM, WATER, Room, Trap, Vegetation
from game.data import spd_parity as parity
from game.data.bestiary import make_monster
from game.data.items import CONSUMABLES, item_base_price, item_visual
from game.data.plants import (BUBBLE_KEY, GRASS_SEED_CHANCE, HERB_ARMOR_KEY,
                              HERB_HEAL_KEY, PLANTS, SEED_KEYS, SEED_PLANTS, armor_block,
                              HEAL_PER_SECOND, WARDEN_SECONDS, is_seed, lotus_preservation, poison_dose,
                              random_plant)
from game.data.zones import boss_for
from game.game import Game
from tests.test_scroll_rage_mirror import fresh_engine


def scene(seed=7, hp=200):
    world, player, engine = fresh_engine("harcos", seed=seed)
    world.rooms = [Room(3, 6, 18, 12)]
    player.max_hp = player.hp = hp
    player.x, player.y = 6.5 * TILE, 10.5 * TILE    # off the stairs
    if player not in world.entities:
        world.entities.append(player)
    return world, player, engine, plants.tile_of(player)


def foe_at(world, tile, kind="gnoll_brute", hp=500):
    foe = make_monster(kind, (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE, 5)
    foe.max_hp = foe.hp = hp
    foe.attack = None
    foe.speed = 0.0
    world.entities.append(foe)
    return foe


def put(entity, tile):
    entity.x, entity.y = (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def run(engine, seconds, step=0.05):
    for _ in range(int(round(seconds / step))):
        engine.update(step)


def tread(engine, entity, key, tile):
    """Grow a plant on a free tile and let somebody walk onto it."""
    engine.level.plants[tile] = key
    put(entity, tile)
    engine.update(0.01)


class TestSeeds(unittest.TestCase):
    def test_eleven_seeds_with_spd_weights_and_prices(self):
        self.assertEqual(len(SEED_KEYS), 11)
        self.assertEqual(set(plants._EFFECTS), set(PLANTS))
        rng = random.Random(2)
        rolls = Counter(random_plant(rng) for _ in range(21000))
        self.assertEqual(set(rolls), set(SEED_PLANTS))
        for key, count in rolls.items():
            self.assertAlmostEqual(count / 1000, PLANTS[key].weight, delta=0.2, msg=key)
        for key in SEED_KEYS:
            self.assertEqual(CONSUMABLES[key].kind, "seed")
            self.assertEqual(item_base_price(key), 30 if "starflower" in key else 10)

    def test_thrown_seed_grows_and_waits_for_somebody_to_enter(self):
        world, player, engine, (tx, ty) = scene()
        player.inventory["seed_sorrowmoss"] = 2
        foe = foe_at(world, (tx + 3, ty))
        self.assertTrue(plants.throw_seed(engine, "seed_sorrowmoss", (foe.x, foe.y)))
        self.assertEqual(player.item_count("seed_sorrowmoss"), 1)
        run(engine, 0.5)
        self.assertEqual(world.plants, {(tx + 3, ty): "sorrowmoss"})    # under it
        self.assertFalse(foe.statuses.has("poison"))
        put(foe, (tx + 4, ty))
        engine.update(0.01)
        put(foe, (tx + 3, ty))
        engine.update(0.01)
        self.assertTrue(foe.statuses.has("poison"))
        self.assertEqual(world.plants, {})

    def test_planting_under_the_hero(self):
        world, player, engine, tile = scene()
        player.inventory["seed_mageroyal"] = 1
        self.assertTrue(engine.use_item("seed_mageroyal"))
        run(engine, 0.5)
        self.assertEqual(world.plants, {tile: "mageroyal"})
        put(player, (tile[0] + 1, tile[1]))
        engine.update(0.01)
        put(player, tile)
        engine.update(0.01)
        self.assertEqual(world.plants, {})

    def test_second_throw_waits_a_second_and_range_is_limited(self):
        world, player, engine, (tx, ty) = scene()
        player.inventory["seed_icecap"] = 5
        aim = ((tx + 3.5) * TILE, player.y)
        self.assertTrue(plants.throw_seed(engine, "seed_icecap", aim))
        self.assertFalse(plants.throw_seed(engine, "seed_icecap", aim))
        run(engine, 1.1)
        self.assertFalse(plants.throw_seed(engine, "seed_icecap", (player.x + 9 * TILE,
                                                                   player.y)))
        self.assertEqual(player.item_count("seed_icecap"), 4)

    def test_a_trap_refuses_the_seed_and_no_seed_is_ever_lost(self):
        world, player, engine, (tx, ty) = scene()
        player.inventory["seed_icecap"] = 2
        level = DungeonGenerator(3).generate(2)
        trap = level.traps[0]
        trap.x, trap.y, trap.armed = (tx + 2.5) * TILE, player.y, True
        world.traps.append(trap)
        plants.throw_seed(engine, "seed_icecap", (trap.x, trap.y))
        self.assertEqual(world.plants, {})
        self.assertEqual([item.key for item in world.items], ["seed_icecap"])
        world.tiles[ty][tx + 4] = CHASM
        player.use_cooldown = 0.0
        plants.throw_seed(engine, "seed_icecap", ((tx + 4.5) * TILE, player.y))
        # Over a chasm it is not thrown at all: it stays in the pack.
        self.assertEqual((world.plants, len(world.items)), ({}, 1))
        self.assertEqual(player.item_count("seed_icecap"), 1)
        world.boss_floor = True             # nothing may lie on a boss floor
        self.assertFalse(plants.throw_seed(engine, "seed_icecap", (trap.x, trap.y)))
        self.assertEqual(player.item_count("seed_icecap"), 1)

    def test_new_plant_replaces_the_old_and_flattens_grass(self):
        world, player, engine, (tx, ty) = scene()
        tile = (tx + 3, ty)
        world.vegetation.append(Vegetation(*tile))
        world.vegetation_blocks.add(tile)
        plants.plant(engine, "sungrass", tile)
        self.assertNotIn(tile, world.vegetation_blocks)
        self.assertTrue(world.vegetation[0].trampled)
        plants.plant(engine, "icecap", tile)
        self.assertEqual(world.plants, {tile: "icecap"})


class TestEffects(unittest.TestCase):
    def test_every_plant_works_on_hero_monster_and_thrown_things(self):
        for key in PLANTS:
            for who in ("hero", "monster", "thing"):
                with self.subTest(plant=key, who=who):
                    world, player, engine, (tx, ty) = scene()
                    tile = (tx + 4, ty)
                    if who == "thing":
                        world.plants[tile] = key
                        self.assertTrue(plants.press(engine, tile))
                    else:
                        entity = player if who == "hero" else foe_at(world, (tx + 2, ty))
                        tread(engine, entity, key, tile)
                    run(engine, 0.3)
                    self.assertNotIn(tile, world.plants)

    def test_levitating_hero_and_flying_monster_do_not_touch_it(self):
        world, player, engine, (tx, ty) = scene()
        player.statuses.add(make_effect("levitate", duration=5.0))
        tread(engine, player, "firebloom", (tx + 2, ty))
        bat = foe_at(world, (tx + 5, ty), "bat")
        tread(engine, bat, "firebloom", (tx + 6, ty))
        self.assertEqual(len(world.plants), 2)

    def test_sungrass_heals_the_full_bar_only_while_standing(self):
        world, player, engine, (tx, ty) = scene(hp=110)
        player.hp = 10
        tread(engine, player, "sungrass", (tx + 2, ty))
        run(engine, 10.0)
        self.assertAlmostEqual(player.hp, 10 + 10 * HEAL_PER_SECOND, delta=1.5)
        # As many seconds as the hero's maximum life at that moment.
        self.assertAlmostEqual(player.statuses.get(HERB_HEAL_KEY).remaining, 100.0, delta=0.5)
        put(player, (tx + 3, ty))
        run(engine, 0.1)
        self.assertFalse(player.statuses.has(HERB_HEAL_KEY))
        life = player.hp
        run(engine, 3.0)
        self.assertEqual(player.hp, life)

    def test_the_warden_carries_the_herb_along_for_a_while(self):
        world, player, engine, (tx, ty) = scene(hp=110)
        player.hero_class, player.hp = "vador", 10
        tread(engine, player, "sungrass", (tx + 2, ty))
        put(player, (tx + 3, ty))
        run(engine, WARDEN_SECONDS - 1.0)
        self.assertTrue(player.statuses.has(HERB_HEAL_KEY))
        self.assertGreater(player.hp, 16)
        put(player, (tx + 2, ty))           # back again: the time away is forgotten
        run(engine, 1.0)
        put(player, (tx + 3, ty))
        run(engine, WARDEN_SECONDS - 1.0)
        self.assertTrue(player.statuses.has(HERB_HEAL_KEY))
        run(engine, 1.5)
        self.assertFalse(player.statuses.has(HERB_HEAL_KEY))

    def test_every_step_on_a_plant_has_its_own_show(self):
        from game.data.plants import PLANTS
        from game.render3d.plant_fx import SHOWS
        self.assertEqual(set(SHOWS), set(PLANTS))
        self.assertEqual(len({show for show, _leaf in SHOWS.values()}), len(PLANTS))
        world, player, engine, (tx, ty) = scene()
        tread(engine, player, "mageroyal", (tx + 2, ty))
        self.assertIn("mageroyal", [fx.get("plant") for fx in engine.fx])

    def test_earthroot_blocks_physical_blows_only(self):
        world, player, engine, (tx, ty) = scene()
        tread(engine, player, "earthroot", (tx + 2, ty))
        block = armor_block(world.floor)
        self.assertEqual(engine.apply_damage(player, block + 4, "physical", None), 4)
        self.assertEqual(engine.apply_damage(player, 5, "fire", None), 5)
        run(engine, 2.0)
        self.assertAlmostEqual(player.statuses.get(HERB_ARMOR_KEY).remaining,
                               player.max_hp - block, delta=0.1)
        put(player, (tx + 4, ty))
        engine.update(0.01)
        self.assertEqual(engine.apply_damage(player, 5, "physical", None), 5)

    def test_fadeleaf_moves_hero_and_monster_far_away(self):
        world, player, engine, (tx, ty) = scene()
        tile = (tx + 2, ty)
        tread(engine, player, "fadeleaf", tile)
        self.assertGreater(player.distance_to(((tile[0] + .5) * TILE,
                                               (tile[1] + .5) * TILE)), 3.9 * TILE)
        foe = foe_at(world, (tx + 6, ty))
        foe.provoked = foe.aggro = True
        tread(engine, foe, "fadeleaf", (tx + 7, ty))
        self.assertFalse(foe.provoked)
        self.assertTrue(foe.can_move_to(world, foe.x, foe.y))

    def test_icecap_freezes_nine_tiles_longer_in_water_until_hit(self):
        world, player, engine, (tx, ty) = scene()
        near, wet, far = (foe_at(world, spot) for spot in
                          ((tx + 5, ty), (tx + 5, ty + 1), (tx + 8, ty)))
        world.tiles[ty + 1][tx + 5] = WATER
        world.plants[(tx + 4, ty)] = "icecap"
        plants.press(engine, (tx + 4, ty))
        self.assertAlmostEqual(near.statuses.get("freeze").remaining, 10.0, delta=0.1)
        self.assertAlmostEqual(wet.statuses.get("freeze").remaining, 30.0, delta=0.1)
        self.assertFalse(far.statuses.has("freeze"))
        engine.apply_damage(near, 3, "physical", player)
        self.assertFalse(near.statuses.has("freeze"))

    def test_firebloom_burns_and_lights_the_grass(self):
        world, player, engine, (tx, ty) = scene()
        world.vegetation.append(Vegetation(tx + 5, ty))
        world.vegetation_blocks.add((tx + 5, ty))
        foe = foe_at(world, (tx + 2, ty))
        tread(engine, foe, "firebloom", (tx + 4, ty))
        self.assertTrue(foe.statuses.has("burn"))
        self.assertGreater(world.vegetation[0].burning, 0.0)

    def test_sorrowmoss_poison_grows_with_depth(self):
        doses = [poison_dose(floor) for floor in range(1, 26)]
        totals = [seconds * damage for seconds, damage in doses]
        self.assertEqual(doses, sorted(doses))
        self.assertGreater(totals[-1], totals[0] * 3)
        world, player, engine, (tx, ty) = scene()
        tread(engine, player, "sorrowmoss", (tx + 2, ty))
        run(engine, 7.0)
        self.assertLess(player.hp, player.max_hp)

    def test_blindweed_blinds_cripples_and_shakes_off_pursuers(self):
        world, player, engine, (tx, ty) = scene()
        foe = foe_at(world, (tx + 4, ty))
        foe.provoked = True
        tread(engine, foe, "blindweed", (tx + 5, ty))
        self.assertTrue(foe.statuses.has("blind") and foe.statuses.has("cripple"))
        self.assertFalse(foe.provoked)
        fresh = make_monster("gnoll_brute", 0, 0, 5)
        foe.attack, foe.speed = fresh.attack, fresh.speed
        engine._monster_decide(foe, foe.attack, 3.0)
        self.assertIsNone(foe.ai_dir)

    def test_stormvine_makes_monsters_stagger(self):
        world, player, engine, (tx, ty) = scene(seed=3)
        foe = foe_at(world, (tx + 4, ty))
        fresh = make_monster("gnoll_brute", 0, 0, 5)
        foe.attack, foe.speed = fresh.attack, fresh.speed
        tread(engine, foe, "stormvine", (tx + 6, ty))
        headings = set()
        for _ in range(80):
            engine.update(0.05)
            if foe.ai_dir is not None:
                headings.add((round(foe.ai_dir[0], 1), round(foe.ai_dir[1], 1)))
        self.assertGreater(len(headings), 3)

    def test_mageroyal_cures_and_starflower_blesses(self):
        world, player, engine, (tx, ty) = scene()
        for key in plants.CURED:
            player.statuses.add(make_effect(key, duration=20.0))
        player.statuses.add(make_effect("burn", duration=20.0))
        tread(engine, player, "mageroyal", (tx + 2, ty))
        self.assertFalse([key for key in plants.CURED if player.statuses.has(key)])
        self.assertTrue(player.statuses.has("burn"))        # not one of the cured
        tread(engine, player, "starflower", (tx + 4, ty))
        self.assertAlmostEqual(player.statuses.get("bless").remaining, 30.0, delta=0.1)

    def test_swiftthistle_stops_the_world_until_he_strikes(self):
        world, player, engine, (tx, ty) = scene()
        foe = foe_at(world, (tx + 9, ty))
        fresh = make_monster("gnoll_brute", 0, 0, 5)
        foe.attack, foe.speed, foe.provoked = fresh.attack, fresh.speed, True
        player.statuses.add(make_effect("bless", duration=20.0))
        tread(engine, player, "swiftthistle", (tx + 2, ty))
        spot, clock = (foe.x, foe.y), engine.time
        world.plants[(tx + 3, ty)] = "sorrowmoss"
        put(player, (tx + 3, ty))
        run(engine, 1.0)
        put(player, (tx + 4, ty))
        run(engine, 2.0)
        self.assertEqual((foe.x, foe.y, engine.time), (*spot, clock))
        self.assertGreater(player.statuses.get("bless").remaining, 19.8)
        self.assertIn((tx + 3, ty), world.plants)           # goes off afterwards
        dummy = foe_at(world, (tx + 4, ty - 1))
        player.attack_cooldown = 0.0
        self.assertTrue(engine.player_attack(dummy))
        run(engine, 0.2)
        self.assertFalse(player.statuses.has(BUBBLE_KEY))
        self.assertNotIn((tx + 3, ty), world.plants)
        self.assertFalse(player.statuses.has("poison"))
        run(engine, 1.0)
        self.assertNotEqual((foe.x, foe.y), spot)

    def test_bubble_runs_out_after_six_seconds(self):
        world, player, engine, (tx, ty) = scene()
        tread(engine, player, "swiftthistle", (tx + 2, ty))
        run(engine, 5.5)
        self.assertTrue(player.statuses.has(BUBBLE_KEY))
        run(engine, 1.0)
        self.assertFalse(player.statuses.has(BUBBLE_KEY))

    def test_dewcatcher_and_seedpod_scatter_their_gifts(self):
        for seed in range(6):
            world, player, engine, (tx, ty) = scene(seed=seed)
            world.plants.update({(tx + 4, ty): "dewcatcher", (tx + 8, ty): "seedpod"})
            plants.press(engine, (tx + 4, ty))
            plants.press(engine, (tx + 8, ty))
            self.assertIn(len(world.floor_dewdrops), range(3, 7))
            self.assertIn(len(world.items), range(2, 5))
            self.assertTrue(all(is_seed(item.key) for item in world.items))


class TestFireAndWands(unittest.TestCase):
    def test_fire_withers_plants_without_their_effect(self):
        world, player, engine, (tx, ty) = scene()
        world.vegetation.append(Vegetation(tx + 4, ty))
        world.vegetation_blocks.add((tx + 4, ty))
        world.plants[(tx + 5, ty)] = "icecap"
        foe = foe_at(world, (tx + 6, ty))
        world.ignite_tile(tx + 4, ty)
        run(engine, 0.2)
        self.assertEqual(world.plants, {})
        self.assertFalse(foe.statuses.has("freeze"))

    def test_fireblast_and_disintegration_clear_plants_blast_wave_sets_them_off(self):
        for key, poisoned in (("wand_fireblast", False), ("wand_disintegration", False),
                              ("wand_blast_wave", True)):
            world, player, engine, (tx, ty) = scene()
            foe = foe_at(world, (tx + 3, ty))
            foe.plant_tile = (tx + 3, ty)
            world.plants[(tx + 3, ty)] = "sorrowmoss"
            wands.Zap(engine, player, key, 0, (foe.x, foe.y)).run()
            self.assertEqual(world.plants, {}, key)
            self.assertEqual(foe.statuses.has("poison"), poisoned, key)

    def test_regrowth_plants_at_the_spd_rate(self):
        for level, odds in ((0, 1 / 3), (4, 2 / 3), (9, 1.0)):
            found = pods = lotus = 0
            tries = 150
            for seed in range(tries):
                world, player, engine, (tx, ty) = scene(seed=seed)
                wands.Zap(engine, player, "wand_regrowth", level,
                          (player.x + 4 * TILE, player.y)).run()
                kinds = list(world.plants.values())
                found += any(key in SEED_PLANTS for key in kinds)
                pods += any(key in ("seedpod", "dewcatcher") for key in kinds)
                lotus += len(world.lotuses)
            self.assertAlmostEqual(found / tries, odds, delta=0.13)
            self.assertAlmostEqual(pods / tries, odds / 2, delta=0.13)
            self.assertEqual(lotus, tries if level >= 9 else 0)

    def test_lotus_saves_seeds_and_sets_plants_off_at_once(self):
        self.assertEqual(lotus_preservation(9), 0.76)
        self.assertEqual(lotus_preservation(15), 1.0)
        world, player, engine, (tx, ty) = scene()
        plants.add_lotus(engine, (tx + 4, ty), 15)
        foe = foe_at(world, (tx + 6, ty))
        plants.plant(engine, "sorrowmoss", (tx + 6, ty))
        self.assertTrue(foe.statuses.has("poison"))
        self.assertEqual([item.key for item in world.items], ["seed_sorrowmoss"])
        run(engine, 71.0)
        self.assertEqual(world.lotuses, [])


class TestSources(unittest.TestCase):
    def test_deck_and_trampled_grass(self):
        deck = parity.CategoryDeck(random.Random(5), using_first=True)
        self.assertEqual(Counter(deck.draw() for _ in range(25))["seed"], 1)
        self.assertEqual(GRASS_SEED_CHANCE, 1 / 25)
        game = Game(seed=99)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=99)
        level = game.level
        found, tries = 0, 3000
        for _ in range(tries):
            level.items.clear()
            level.trample_events.append((int(game.player.x // TILE),
                                         int(game.player.y // TILE)))
            game._collect_grass_tramples()
            found += any(is_seed(item.key) for item in level.items)
        self.assertAlmostEqual(found / tries, 1 / 25, delta=0.012)

    def test_planted_rooms_on_real_floors(self):
        floors = planted = 0
        for seed in range(14):
            generator = DungeonGenerator(seed)
            for floor in (2, 3, 7, 12):
                level = generator.generate(floor)
                floors += 1
                planted += bool(level.plants)
                occupied = {plants.tile_of(e) for e in level.entities}
                for tile, key in level.plants.items():
                    self.assertIn(key, PLANTS)
                    self.assertNotEqual(key, "firebloom")
                    self.assertFalse(level.is_solid_tile(*tile))
                    self.assertNotIn(tile, occupied)
                    self.assertNotIn(tile, level.vegetation_blocks)
        self.assertGreater(planted / floors, 0.06)
        self.assertLess(planted / floors, 0.38)

    def test_boss_floors_stay_bare_and_floors_repeat(self):
        for floor in (5, 10):
            self.assertIsNotNone(boss_for(floor))
            self.assertEqual(DungeonGenerator(4).generate(floor).plants, {})
        seed = next(s for s in range(60) if DungeonGenerator(s).generate(2).plants)
        self.assertEqual(DungeonGenerator(seed).generate(2).plants,
                         DungeonGenerator(seed).generate(2).plants)


class TestGameAndSave(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=99)
        self.addCleanup(self.game.audio.shutdown)
        self.game.start_new_game("harcos", seed=99)

    def spot(self, gap=2):
        player, level = self.game.player, self.game.level
        tx, ty = plants.tile_of(player)
        return next((x, y) for y in range(ty - gap, ty + gap + 1)
                    for x in range(tx - gap, tx + gap + 1)
                    if (x, y) != (tx, ty) and plants.bare(level, (x, y)))

    def test_backpack_aim_and_quick_slot(self):
        game, player = self.game, self.game.player
        player.inventory["seed_sungrass"] = 2
        game._use_item("seed_sungrass")
        self.assertEqual(game.throw_aim, "seed_sungrass")
        game.draw()
        tile = self.spot()
        world = ((tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE)
        self.assertTrue(game._throw_at(world))
        self.assertIsNone(game.throw_aim)
        self.assertEqual(game.level.plants.get(tile), "sungrass")
        player.use_cooldown = 0.0
        player.quick_slots[4] = "seed_sungrass"
        game._use_slot("seed_sungrass")
        self.assertEqual(player.item_count("seed_sungrass"), 0)

    def test_plants_and_embers_are_drawn_after_a_full_rebuild(self):
        game = self.game
        tile = self.spot()
        game.level.plants[tile] = "firebloom"
        barrel = next((p[0], p[1]) for p in game.level.decor_props
                      if p[3] == "sewer_barrel")
        wands.remove_decor(game.level, barrel)
        for fresh in (False, True):
            if fresh:
                game.renderer.reset_level()
            game.draw()
            faces = game.renderer._static_faces_by_tile
            self.assertTrue([f for f in faces[tile] if f.kind == "plant"], fresh)
            self.assertTrue([f for f in faces[barrel] if f.kind == "ember"], fresh)
        game.level.plants.clear()
        game.draw()
        self.assertFalse([f for f in game.renderer._static_faces_by_tile[tile]
                          if f.kind == "plant"])

    def test_save_round_trip(self):
        game, player, level = self.game, self.game.player, self.game.level
        tile = self.spot()
        level.plants = {tile: "starflower"}
        level.lotuses = [dict(tx=tile[0], ty=tile[1], level=9, life=30.0)]
        player.inventory["seed_icecap"] = 3
        player.statuses.add(make_effect(HERB_ARMOR_KEY, duration=17.0))
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, Path(folder))
            other = Game(seed=1)
            self.addCleanup(other.audio.shutdown)
            load_game_file(other, path)
        self.assertEqual(other.level.plants, {tile: "starflower"})
        self.assertEqual(other.level.lotuses, level.lotuses)
        self.assertEqual(other.player.item_count("seed_icecap"), 3)
        self.assertAlmostEqual(other.player.statuses.get(HERB_ARMOR_KEY).remaining, 17.0,
                               delta=0.2)

    def test_used_up_plant_does_not_grow_back(self):
        game = self.game
        tile = self.spot()
        game.level.plants = {tile: "icecap"}
        plants.wither(game.engine, tile)
        state = game.level.snapshot_state()
        fresh = DungeonGenerator(99).generate(1)
        fresh.plants = {tile: "icecap"}
        fresh.apply_state(state)
        self.assertEqual(fresh.plants, {})


class TestModels(unittest.TestCase):
    def test_every_plant_and_seed_has_its_own_model(self):
        from game.render3d.models import build_model, has_model
        shapes = set()
        for key in (*PLANTS, "lotus"):
            self.assertTrue(has_model(f"plant_{key}"))
            mesh = build_model(f"plant_{key}", (1, 2, 3))
            self.assertLess(len(mesh.faces), 700, key)
            self.assertLess(mesh.bounds()[0], 0.5, key)
            shapes.add((len(mesh.faces), len(mesh.vertices)))
        self.assertEqual(len(shapes), len(PLANTS) + 1)
        colors = {build_model(item_visual(key), (1, 2, 3)).faces[0].color
                  for key in SEED_KEYS}
        self.assertEqual(len(colors), len(SEED_KEYS))


if __name__ == "__main__":
    pygame.init()
    unittest.main()
