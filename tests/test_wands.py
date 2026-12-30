"""The thirteen wands: scaling +0..+15, drop odds, effects, embers, UI, saves."""
import math
import os
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.config import TILE
from game.core import wands
from game.core.dungeon_generator import DungeonGenerator
from game.core.save_txt import load_game_file, save_game
from game.core.world import CHASM, FLOOR, WATER, Bookshelf, Vegetation
from game.data import spd_parity as parity
from game.data.bestiary import make_monster
from game.data.items import (CONSUMABLES, item_base_price, item_display_name,
                             item_visual, split_upgrade, upgraded_key)
from game.data.wands import (RECHARGE_PER_LEVEL, SHOP_CHANCE, VAULT_CHANCE, WANDS,
                             WAND_KEYS, is_wand, power_step, recharge_time,
                             roll_wand, wand_level, wand_lines, wand_stats)
from game.game import Game
from tests.test_scroll_rage_mirror import fresh_engine

LEVELS = range(16)


def at_level(key, level, tenths=250):
    return f"{key}+{level}^{tenths}" if level else f"{key}^{tenths}"


def setup(key, level=0, foes=1, kind="gnoll_brute", gap=3, seed=7, hp=100000):
    """An open room with the hero at the left and ``foes`` in a line."""
    world, player, engine = fresh_engine("varazslo", seed=seed)
    row = []
    for index in range(foes):
        foe = make_monster(kind, player.x + (gap + index) * TILE, player.y, 5)
        foe.max_hp = foe.hp = hp
        foe.attack = None
        foe.speed = 0.0
        world.entities.append(foe)
        row.append(foe)
    wand = at_level(key, level)
    player.inventory[wand] = 1
    player.facing = (1.0, 0.0)
    return world, player, engine, row, wand


def fire(engine, key, aim=None, target=None):
    """Zap and let the short windup run out."""
    done = wands.zap(engine, key, aim, target)
    for _ in range(20):
        engine.update(1 / 60)
    return done


def run(engine, seconds):
    for _ in range(int(seconds * 30)):
        engine.update(1 / 30)


class TestScaling(unittest.TestCase):
    """Every wand, plain to +15: damage, recharge and size of the effect."""

    #: The numbers that make up each wand's effect besides damage.
    EFFECT = {
        "wand_magic_missile": (), "wand_fireblast": ("reach", "angle", "burn"),
        "wand_frost": ("chill", "chill_water"), "wand_lightning": (),
        "wand_disintegration": ("reach",),
        "wand_prismatic_light": ("blind_chance", "blind"),
        "wand_corrosion": ("radius",), "wand_living_earth": ("armor",),
        "wand_blast_wave": ("push", "push_near", "stun"),
        "wand_corruption": ("power", "weaken"), "wand_warding": ("energy",),
        "wand_regrowth": ("reach", "angle", "grass", "root", "pod", "plant"),
        "wand_transfusion": ("barrier", "charm", "heal_extra"),
    }

    def test_there_are_thirteen_and_each_is_covered(self):
        self.assertEqual(len(WAND_KEYS), 13)
        self.assertEqual(set(self.EFFECT), set(WAND_KEYS))
        self.assertEqual(set(wands._EFFECTS), set(WAND_KEYS))

    def test_damage_grows_on_every_level(self):
        for key in WAND_KEYS:
            bands = [wand_stats(key, n)["damage"] for n in LEVELS]
            if bands[0] is None:
                self.assertIn(key, ("wand_corruption", "wand_regrowth"))
                continue
            for n, (old, new) in enumerate(zip(bands, bands[1:]), 1):
                with self.subTest(wand=key, level=n):
                    self.assertGreaterEqual(new[0], old[0])
                    self.assertGreater(sum(new), sum(old))
                    self.assertLessEqual(new[0], new[1])

    def test_effect_never_shrinks_and_ends_bigger(self):
        for key, fields in self.EFFECT.items():
            for field in fields:
                values = [wand_stats(key, n)[field] for n in LEVELS]
                with self.subTest(wand=key, field=field):
                    self.assertEqual(values, sorted(values))
                    self.assertGreater(values[-1], values[0])

    def test_recharge_drops_three_quarters_of_a_second_per_level(self):
        for key in WAND_KEYS:
            for tenths in (150, 274, 350):
                times = [recharge_time(at_level(key, n, tenths)) for n in LEVELS]
                self.assertAlmostEqual(times[0], tenths / 10)
                for old, new in zip(times, times[1:]):
                    self.assertAlmostEqual(old - new, RECHARGE_PER_LEVEL)
        self.assertEqual(RECHARGE_PER_LEVEL, 0.75)
        self.assertAlmostEqual(recharge_time("wand_frost+15^150"), 3.75)
        self.assertAlmostEqual(recharge_time("wand_frost+15^350"), 23.75)

    def test_rolled_recharge_covers_15_to_35_evenly(self):
        rng = random.Random(4)
        times = [recharge_time(roll_wand(rng, 0)) for _ in range(6000)]
        self.assertGreaterEqual(min(times), 15.0)
        self.assertLessEqual(max(times), 35.0)
        for low in (15, 20, 25, 30):
            share = sum(low <= t < low + 5 for t in times) / len(times)
            self.assertAlmostEqual(share, 0.25, delta=0.03)

    def test_measured_damage_follows_the_table(self):
        """Real zaps in the engine, both ends of the scale and the middle."""
        single = [key for key in WAND_KEYS
                  if key not in ("wand_corruption", "wand_regrowth", "wand_warding",
                                 "wand_corrosion")]
        for key in single:
            means = []
            for level in (0, 5, 10, 15):
                kind = "skeleton" if key == "wand_transfusion" else "gnoll_brute"
                world, player, engine, (foe,), wand = setup(key, level, kind=kind)
                foe.ac = 10
                foe.damage_reduction = 0
                low, high = wand_stats(key, level)["damage"]
                hits = []
                for _ in range(30):
                    foe.x, foe.y = player.x + 3 * TILE, player.y
                    foe.statuses.clear_all()
                    foe.hp = foe.max_hp
                    player.wand_charge.clear()
                    player.pending = None
                    zap = wands.Zap(engine, player, key, level, (foe.x, foe.y))
                    zap.run()
                    hits.append(foe.max_hp - foe.hp)
                    for ally in list(world.allies):
                        ally.alive = False
                        world.allies.remove(ally)
                means.append(sum(hits) / len(hits))
                with self.subTest(wand=key, level=level):
                    self.assertGreater(min(hits), 0)
                    if key not in ("wand_blast_wave", "wand_prismatic_light"):
                        self.assertLessEqual(max(hits), high * 1.5 + 1)
            with self.subTest(wand=key):
                self.assertEqual(means, sorted(means))
                self.assertGreater(means[-1], means[0] * 2)

    def test_every_level_shows_its_numbers(self):
        for key in WAND_KEYS:
            texts = {tuple(wand_lines(key, n)) for n in LEVELS}
            self.assertEqual(len(texts), 16, key)


class TestCasting(unittest.TestCase):
    def test_zap_keeps_the_wand_and_starts_its_own_recharge(self):
        for key in WAND_KEYS:
            _w, player, engine, _f, wand = setup(key, 3)
            with self.subTest(wand=key):
                self.assertTrue(engine.use_item(wand))
                self.assertEqual(player.item_count(wand), 1)
                self.assertAlmostEqual(player.wand_charge[wand], 25.0 - 2.25)
                run(engine, 1.0)
                self.assertFalse(wands.zap(engine, wand, None))
                for _ in range(230):
                    player.tick_cooldowns(0.1)
                self.assertNotIn(wand, player.wand_charge)

    def test_two_wands_recharge_apart(self):
        _w, player, engine, (foe,), wand = setup("wand_frost")
        player.inventory["wand_lightning^300"] = 1
        fire(engine, wand)
        self.assertTrue(fire(engine, "wand_lightning^300"))
        self.assertLess(player.wand_charge[wand], player.wand_charge["wand_lightning^300"])

    def test_recharging_scroll_fills_wands(self):
        _w, player, engine, _f, wand = setup("wand_frost")
        fire(engine, wand)
        player.inventory["recharging"] = 1
        self.assertTrue(engine.use_item("recharging"))
        self.assertEqual(player.wand_charge, {})

    def test_a_wall_stops_bolts_but_not_disintegration(self):
        for key, passes in (("wand_magic_missile", False), ("wand_frost", False),
                            ("wand_disintegration", True)):
            world, player, engine, (foe,), wand = setup(key)
            for ty in range(24):
                world.tiles[ty][int(player.x // TILE) + 2] = 0
            fire(engine, wand, (foe.x, foe.y))
            self.assertEqual(foe.hp < foe.max_hp, passes, key)

    def test_magic_missile_lends_its_level(self):
        _w, player, engine, (foe,), wand = setup("wand_magic_missile", 6)
        player.inventory["wand_corrosion^200"] = 1
        fire(engine, wand)
        fire(engine, "wand_corrosion^200", (foe.x, foe.y))
        gas = [g for g in engine.ground_effects if g["kind"] == "wand_gas"]
        self.assertEqual(gas[0]["damage"], 8)
        self.assertIsNone(player.wand_boost)

    def test_frost_slows_longer_in_water(self):
        left = []
        for tile in (FLOOR, WATER):
            world, player, engine, (foe,), wand = setup("wand_frost", 2)
            world.tiles[int(foe.y // TILE)][int(foe.x // TILE)] = tile
            fire(engine, wand)
            left.append(foe.statuses.get("slow").remaining)
        self.assertAlmostEqual(left[1] - left[0], 2.0, delta=0.05)

    def test_lightning_jumps_and_shares_its_damage(self):
        _w, player, engine, foes, wand = setup("wand_lightning", 5, foes=3)
        fire(engine, wand)
        self.assertTrue(all(foe.hp < foe.max_hp for foe in foes))

    def test_prismatic_light_reveals_traps(self):
        world, player, engine, (foe,), wand = setup("wand_prismatic_light")
        trap = SimpleNamespace(x=player.x + 2 * TILE, y=player.y, revealed=False,
                               name="Próbacsapda", armed=False, triggered=True)
        world.traps.append(trap)
        wands.Zap(engine, player, "wand_prismatic_light", 0, (foe.x, foe.y)).run()
        self.assertTrue(trap.revealed)

    def test_corrosive_cloud_bites_every_second_and_fades(self):
        _w, player, engine, (foe,), wand = setup("wand_corrosion", 4)
        fire(engine, wand, (foe.x, foe.y))
        run(engine, 8.0)
        self.assertGreaterEqual(foe.max_hp - foe.hp, 5 * 4)
        self.assertFalse([g for g in engine.ground_effects if g["kind"] == "wand_gas"])

    def test_living_earth_raises_a_guardian(self):
        world, player, engine, (foe,), wand = setup("wand_living_earth", 2)
        for _ in range(6):
            player.wand_charge.clear()
            fire(engine, wand)
            if world.allies:
                break
        guard = world.allies[0]
        self.assertEqual(guard.ally_kind, "guardian")
        self.assertEqual(guard.max_hp, 32)
        xp = player.xp
        guard.hp = 1
        engine.apply_damage(guard, 50, "physical", foe)
        self.assertFalse(guard.alive)
        self.assertEqual((world.allies, player.xp), ([], xp))

    def test_blast_wave_pushes_further_when_upgraded_and_into_chasms(self):
        flown = []
        for level in (0, 4):
            _w, player, engine, (foe,), wand = setup("wand_blast_wave", level)
            before = foe.x
            fire(engine, wand)
            flown.append(foe.x - before)
        self.assertGreater(flown[1], flown[0] + TILE)
        world, player, engine, (foe,), wand = setup("wand_blast_wave", 2)
        for ty in range(24):
            world.tiles[ty][int(foe.x // TILE) + 2] = CHASM
        fire(engine, wand)
        self.assertFalse(foe.alive)

    def test_blast_wave_stuns_everyone_it_throws(self):
        for level in (0, 15):
            _w, player, engine, foes, wand = setup("wand_blast_wave", level, foes=2)
            wands.Zap(engine, player, "wand_blast_wave", level,
                      (foes[0].x, foes[0].y)).run()
            for foe in foes:
                self.assertGreaterEqual(foe.statuses.get("stun").remaining,
                                        1.5 + 0.1 * level - 0.01)

    def test_blast_wave_throws_a_bystander_over_the_rim(self):
        world, player, engine, foes, wand = setup("wand_blast_wave", 4, foes=2, gap=4)
        foes[1].x, foes[1].y = foes[0].x, foes[0].y + 1.2 * TILE
        rim = int(foes[1].y // TILE) + 2
        for tx in range(24):
            world.tiles[rim][tx] = CHASM
        fire(engine, wand, (foes[0].x, foes[0].y))
        self.assertTrue(foes[0].alive)
        self.assertFalse(foes[1].alive)

    def test_blast_wave_too_close_throws_the_hero_too(self):
        world, player, engine, (foe,), wand = setup("wand_blast_wave", 4, gap=1)
        foe.x = player.x + 1.2 * TILE
        before, life = player.x, player.hp
        fire(engine, wand)
        self.assertLess(player.x, before)
        # Farther away the hero keeps his footing.
        world, player, engine, (foe,), wand = setup("wand_blast_wave", 4, gap=4)
        before = player.x
        fire(engine, wand)
        self.assertEqual(player.x, before)
        self.assertEqual(player.hp, life)

    def test_blast_wave_can_drop_the_hero_a_floor(self):
        game = Game(seed=99)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("varazslo", seed=99)
        player, level = game.player, game.level
        level.entities[:] = [player]
        game.transition = None
        for tx in range(len(level.tiles[0])):
            level.tiles[int(player.y // TILE) + 1][tx] = CHASM
        foe = make_monster("rat", player.x, player.y - 1.1 * TILE, 1)
        level.entities.append(foe)
        wands.Zap(game.engine, player, "wand_blast_wave", 4, (foe.x, foe.y)).run()
        self.assertTrue(game.engine.hero_fall)
        game.update(1 / 60)
        self.assertEqual(game.floor, 2)
        self.assertTrue(player.statuses.has("cripple"))
        self.assertLess(player.hp, player.max_hp)

    def test_corruption_turns_a_wounded_rat_but_never_a_boss(self):
        world, player, engine, (rat,), wand = setup("wand_corruption", 0, kind="rat",
                                                    hp=20)
        rat.hp = 5
        fire(engine, wand)
        self.assertEqual(rat.team, player.team)
        self.assertIn(rat, world.allies)
        self.assertNotIn(rat, engine.enemies_of(player.team)
                         if hasattr(engine, "enemies_of") else [])
        world, player, engine, (boss,), wand = setup("wand_corruption", 15, kind="rat")
        boss.is_boss = True
        boss.hp = 1
        fire(engine, wand)
        self.assertNotEqual(boss.team, player.team)

    def test_corruption_scales(self):
        """The share of life below which a brute turns rises with the level."""
        def threshold(level):
            power = wand_stats("wand_corruption", level)["power"]
            foe = make_monster("gnoll_brute", 0, 0, 5)
            foe.max_hp = 1000
            for hp in range(1000, 0, -10):
                foe.hp = hp
                if power > wands.corruption_resist(foe):
                    return hp
            return 0
        shares = [threshold(level) for level in LEVELS]
        self.assertEqual(shares, sorted(shares))
        self.assertGreater(shares[-1], shares[0])

    def test_corrupted_enemy_fights_for_the_hero(self):
        world, player, engine, (rat, brute), _wand = setup(
            "wand_corruption", foes=2, kind="rat")
        fresh = make_monster("rat", 0, 0, 5)
        rat.attack, rat.speed = fresh.attack, fresh.speed
        wands.corrupt(engine, rat)
        run(engine, 8.0)
        self.assertLess(brute.hp, brute.max_hp)
        self.assertEqual(player.hp, player.max_hp)

    def test_wards_shoot_stack_and_run_out_of_energy(self):
        world, player, engine, (foe,), wand = setup("wand_warding", 1)
        aim = (player.x + 2 * TILE, player.y + 2 * TILE)
        for tier in (1, 2, 3):
            player.wand_charge.clear()
            self.assertTrue(fire(engine, wand, aim))
            self.assertEqual(len(world.allies), 1)
            self.assertEqual(world.allies[0].tier, tier)
        player.wand_charge.clear()
        self.assertFalse(wands.zap(engine, wand, aim))
        self.assertEqual(player.wand_charge, {})
        ward = world.allies[0]
        self.assertEqual((ward.sprite, ward.max_hp), ("wand_ward_3", 1))
        run(engine, 2.0)
        self.assertLess(foe.hp, foe.max_hp)
        run(engine, 8.0)
        self.assertEqual(world.allies, [])      # five shots, then it is spent
        self.assertEqual(ward.shots, 5)

    def test_a_sentry_pays_for_its_shots_and_can_be_mended(self):
        world, player, engine, (foe,), wand = setup("wand_warding", 4, hp=5000)
        aim = (player.x + 2 * TILE, player.y + 2 * TILE)
        for _ in range(6):
            player.wand_charge.clear()
            self.assertTrue(fire(engine, wand, aim))
        sentry = world.allies[0]
        self.assertEqual((sentry.tier, sentry.max_hp), (6, 84))
        before, shots = sentry.hp, sentry.shots
        run(engine, 3.0)
        self.assertEqual(before - sentry.hp, 7 * (sentry.shots - shots))
        self.assertGreater(sentry.shots, shots)
        tired = sentry.hp
        player.wand_charge.clear()
        sentry.shot_timer = 99.0
        self.assertTrue(fire(engine, wand, aim))    # no energy left: it mends
        self.assertEqual((sentry.tier, sentry.hp), (6, tired + 16))

    def test_a_ward_never_grows_inside_a_creature(self):
        world, player, engine, (foe,), wand = setup("wand_warding", 2, hp=5000)
        self.assertTrue(fire(engine, wand, (foe.x, foe.y)))
        ward = world.allies[0]
        self.assertNotEqual((int(ward.x // TILE), int(ward.y // TILE)),
                            (int(foe.x // TILE), int(foe.y // TILE)))

    def test_regrowth_grows_more_and_roots(self):
        grown = []
        for level in (0, 4, 15):
            world, player, engine, (foe,), wand = setup("wand_regrowth", level)
            fire(engine, wand)
            self.assertTrue(foe.statuses.has("root"))
            grown.append(len(world.vegetation))
        self.assertEqual(grown, sorted(grown))
        self.assertGreater(grown[2], grown[0] * 3)

    def test_transfusion_heals_allies_with_own_blood(self):
        world, player, engine, (rat,), wand = setup("wand_transfusion", 3, kind="rat",
                                                    hp=50)
        wands.corrupt(engine, rat)
        rat.hp = 10
        life = player.hp
        rat.x = player.x + 2 * TILE
        wands.Zap(engine, player, "wand_transfusion", 3, (rat.x, rat.y)).run()
        self.assertLess(player.hp, life)
        self.assertGreaterEqual(rat.hp, 10 + 9)


class TestEmbers(unittest.TestCase):
    """The Wand of Fireblast burns flammable decor down to embers."""

    def scene(self):
        world, player, engine, _f, wand = setup("wand_fireblast", foes=0)
        tx, ty = int(player.x // TILE), int(player.y // TILE)
        return world, player, engine, wand, tx, ty

    def test_barrel_barricade_banner_and_carpet_become_embers(self):
        world, player, engine, wand, tx, ty = self.scene()
        world.decor_props += [(tx + 2, ty, 0, "sewer_barrel"),
                              (tx + 2, ty + 1, 0, "ritual_banner"),
                              (tx + 3, ty + 1, 0, "flaming_brazier")]
        world.barricades.append((tx + 3, ty, "barricade", 1.0))
        world.solid_props |= {(tx + 2, ty), (tx + 3, ty)}
        world.carpets[(tx + 1, ty)] = "hall"
        fire(engine, wand)
        self.assertEqual(world.burned_decor, {})        # it takes time to burn
        self.assertIn((tx + 2, ty), world.burning_decor)
        run(engine, wands.DECOR_BURN_SECONDS + 0.5)
        for tile in ((tx + 2, ty), (tx + 2, ty + 1), (tx + 1, ty)):
            self.assertIs(world.burned_decor.get(tile), True, tile)
        self.assertNotIn((tx + 2, ty), world.solid_props)
        self.assertEqual([p[3] for p in world.decor_props], ["flaming_brazier"])
        self.assertEqual(world.carpets, {})

    def test_second_zap_reaches_what_stood_behind(self):
        world, player, engine, wand, tx, ty = self.scene()
        for step in (2, 3):
            world.barricades.append((tx + step, ty, "barricade", 1.0))
            world.solid_props.add((tx + step, ty))
        for _ in range(2):
            player.wand_charge.clear()
            fire(engine, wand)
            run(engine, 3.5)
        self.assertEqual(world.barricades, [])

    def test_grass_and_shelves_burn(self):
        world, player, engine, wand, tx, ty = self.scene()
        world.vegetation.append(Vegetation(tx + 2, ty, 1.0))
        world.vegetation_blocks.add((tx + 2, ty))
        world.bookshelves.append(Bookshelf(tx + 3, ty, tx + 2, ty))
        fire(engine, wand)
        self.assertGreater(world.bookshelves[0].burning, 0.0)
        run(engine, 14.0)
        self.assertTrue(world.vegetation[0].charred)
        self.assertTrue(world.bookshelves[0].charred)

    def test_stone_does_not_burn_and_frost_saves_the_barrel(self):
        world, player, engine, wand, tx, ty = self.scene()
        world.barricades.append((tx + 2, ty + 1, "stone_column", 1.0))
        world.decor_props.append((tx + 2, ty, 0, "sewer_barrel"))
        world.solid_props |= {(tx + 2, ty + 1), (tx + 2, ty)}
        fire(engine, wand)
        self.assertNotIn((tx + 2, ty + 1), world.burning_decor)
        player.inventory["wand_frost^200"] = 1
        fire(engine, "wand_frost^200", ((tx + 2.5) * TILE, player.y))
        run(engine, 4.0)
        self.assertEqual(len(world.decor_props), 1)

    def test_disintegration_leaves_dust_not_embers(self):
        world, player, engine, _wand, tx, ty = self.scene()
        world.decor_props.append((tx + 2, ty, 0, "sewer_barrel"))
        wands.Zap(engine, player, "wand_disintegration", 0,
                  ((tx + 4) * TILE, player.y)).run()
        self.assertEqual(world.burned_decor, {(tx + 2, ty): False})

    def test_embers_show_in_the_renderer(self):
        game = Game(seed=99)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("varazslo", seed=99)
        game.draw()
        renderer = next(v for v in vars(game).values()
                        if hasattr(v, "_sync_dynamic_cache"))
        tile = next((p[0], p[1]) for p in game.level.decor_props
                    if p[3] == "sewer_barrel")
        wands.remove_decor(game.level, tile)
        self.assertIn(("burned", (True,)),
                      renderer._dynamic_states(game.level)[tile][1])
        game.draw()


class TestDropOdds(unittest.TestCase):
    def test_ground_deck_gives_one_wand_in_25(self):
        deck = parity.CategoryDeck(random.Random(5), using_first=True)
        self.assertEqual(Counter(deck.draw() for _ in range(25))["wand"], 1)

    def test_kinds_and_levels_follow_spd(self):
        rng = random.Random(11)
        rolls = [roll_wand(rng) for _ in range(13000)]
        kinds = Counter(split_upgrade(key)[0] for key in rolls)
        levels = Counter(wand_level(key) for key in rolls)
        self.assertEqual(set(kinds), set(WAND_KEYS))
        self.assertLess(max(kinds.values()) / min(kinds.values()), 1.3)
        for level, share in ((0, 2 / 3), (1, 4 / 15), (2, 1 / 15)):
            self.assertAlmostEqual(levels[level] / len(rolls), share, delta=0.02)

    def test_vault_and_shop_odds_and_real_floors(self):
        from game.core.dungeon_generator import derive_seed
        n = 6000
        vault = sum(random.Random(derive_seed(s + 7340611, 8)).random() < VAULT_CHANCE
                    for s in range(n)) / n
        shop = sum(random.Random(derive_seed(s + 7340612, 6)).random() < SHOP_CHANCE
                   for s in range(n)) / n
        self.assertAlmostEqual(vault, 1 / 3, delta=0.03)
        self.assertAlmostEqual(shop, 0.10, delta=0.02)

        shops = 0
        for seed in range(40):
            level = DungeonGenerator(seed).generate(6)
            stock = [entry["key"] for entry in level.shop["stock"] if is_wand(entry["key"])]
            expected = random.Random(derive_seed(level.seed + 7340612, 6)).random() \
                < SHOP_CHANCE
            self.assertEqual(len(stock), int(expected), seed)
            self.assertTrue(all(wand_level(key) == 0 for key in stock))
            shops += len(stock)
        self.assertGreater(shops, 0)

    def test_diamond_chest_holds_a_wand_about_one_time_in_three(self):
        chests = found = 0
        for seed in range(48):
            level = DungeonGenerator(seed).generate(8 + seed % 2)
            for chest in level.chests:
                if chest.diamond_locked:
                    chests += 1
                    found += any(is_wand(key) for key in chest.loot)
        self.assertGreater(chests, 7)       # about every fourth floor has one
        self.assertGreater(found / chests, 0.12)
        self.assertLess(found / chests, 0.58)

    def test_ground_wands_lie_on_real_floors(self):
        found = 0
        for seed in range(12):
            generator = DungeonGenerator(seed)
            for floor in (1, 2, 3, 4):
                level = generator.generate(floor)
                found += sum(is_wand(item.key) for item in level.items)
        self.assertGreater(found, 2)


class TestItemUpgradeSaveAndUi(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=99)
        self.addCleanup(self.game.audio.shutdown)
        self.game.start_new_game("harcos", seed=99)

    def test_key_name_and_price(self):
        self.assertEqual(split_upgrade("wand_frost+3^274"), ("wand_frost", 3))
        self.assertEqual(upgraded_key("wand_frost+3^274", 4), "wand_frost+4^274")
        self.assertEqual(item_display_name("wand_frost+3^274"), "Fagy pálcája +3")
        self.assertEqual(item_base_price("wand_frost+3^274"), 300)
        for key in WAND_KEYS:
            self.assertEqual(CONSUMABLES[key].kind, "wand")

    def test_upgrade_to_15_keeps_the_rolled_time(self):
        player = self.game.player
        player.inventory = {"wand_frost^274": 1}
        player.quick_slots = ["wand_frost^274"]
        key = "wand_frost^274"
        for level in range(1, 16):
            self.assertEqual(player.upgrade_wand(key), level)
            key = player.last_upgraded_key
            self.assertAlmostEqual(recharge_time(key), 27.4 - 0.75 * level)
        self.assertEqual(player.inventory, {"wand_frost+15^274": 1})
        self.assertEqual(player.quick_slots, ["wand_frost+15^274"])

    def test_upgrade_menu_offers_and_raises_the_wand(self):
        game, player = self.game, self.game.player
        player.inventory["wand_fireblast^300"] = 1
        player.inventory["upgrade_scroll"] = 1
        game._apply_upgrade(("wand", "wand_fireblast^300"))
        self.assertEqual(player.item_count("wand_fireblast+1^300"), 1)

    def test_save_round_trip(self):
        game, player, level = self.game, self.game.player, self.game.level
        player.inventory["wand_fireblast+2^300"] = 1
        player.quick_slots[3] = "wand_fireblast+2^300"
        player.wand_charge = {"wand_fireblast+2^300": 12.5}
        tile = next((p[0], p[1]) for p in level.decor_props if p[3] == "sewer_barrel")
        wands.remove_decor(level, tile)
        rows = len(level.vegetation)
        grown = next((x, y) for y in range(len(level.tiles))
                     for x in range(len(level.tiles[0]))
                     if level.grow_grass(x, y))
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, Path(folder))
            other = Game(seed=1)
            self.addCleanup(other.audio.shutdown)
            load_game_file(other, path)
        self.assertEqual(other.player.item_count("wand_fireblast+2^300"), 1)
        self.assertAlmostEqual(other.player.wand_charge["wand_fireblast+2^300"], 12.5,
                               delta=0.11)
        self.assertIn("wand_fireblast+2^300", other.player.quick_slots)
        self.assertIs(other.level.burned_decor.get(tile), True)
        self.assertNotIn(tile, [(p[0], p[1]) for p in other.level.decor_props])
        self.assertIn(grown, other.level.vegetation_blocks)
        if len(level.vegetation) > rows:
            self.assertEqual(len(other.level.vegetation), rows + 1)

    def test_quick_slot_and_backpack_aim(self):
        game, player = self.game, self.game.player
        key = "wand_magic_missile^200"
        player.inventory[key] = 1
        player.quick_slots = [key]
        game._use_slot(key)
        self.assertIn(key, player.wand_charge)
        player.wand_charge.clear()
        player.pending = None
        game._use_item(key)
        self.assertEqual(game.throw_aim, key)
        game.draw()
        self.assertTrue(game._throw_at((player.x + 60, player.y)))
        self.assertIsNone(game.throw_aim)
        self.assertEqual(player.item_count(key), 1)
        game.draw()

    def test_bag_and_upgrade_window_draw(self):
        game, player = self.game, self.game.player
        for key in WAND_KEYS:
            player.inventory[f"{key}+3^222"] = 1
        game.show_inventory = True
        game.draw()


class TestModels(unittest.TestCase):
    def test_thirteen_different_models_in_bag_and_hand(self):
        from game.render3d.models import build_model, build_weapon_in_hand, has_model
        from game.render3d.weapon_pose import weapon_family
        shapes = set()
        for key, wand in WANDS.items():
            sprite = item_visual(f"{key}+2^200")
            self.assertEqual(sprite, f"item_{key}")
            self.assertTrue(has_model(sprite))
            mesh = build_model(sprite, tuple(wand.color))
            self.assertLess(len(mesh.faces), 600, key)
            shapes.add((len(mesh.vertices), len(mesh.faces)))
            self.assertTrue(build_weapon_in_hand(key, wand.color).faces)
            self.assertEqual(weapon_family(f"{key}+2^200"), "staff")
        self.assertEqual(len(shapes), 13)


if __name__ == "__main__":
    unittest.main()
