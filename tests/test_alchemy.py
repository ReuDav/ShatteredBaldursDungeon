"""The alchemy pot: SPD's seed recipes, one pot per region, its window."""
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
from game.core import alchemy
from game.core.dungeon_generator import DungeonGenerator
from game.core.save_txt import load_game_file, save_game
from game.data.items import POTION_KEYS
from game.data.plants import SEED_KEYS
from game.game import Game

SUN, ICE, FIRE = "seed_sungrass", "seed_icecap", "seed_firebloom"


class TestRecipes(unittest.TestCase):
    def test_every_seed_has_its_spd_potion(self):
        self.assertEqual(set(alchemy.RECIPES), set(SEED_KEYS))
        self.assertEqual(len(set(alchemy.RECIPES.values())), 11)
        for potion in (*alchemy.RECIPES.values(), *alchemy.RANDOM_POTIONS):
            self.assertIn(potion, POTION_KEYS)
        self.assertNotIn("strength_potion", alchemy.RANDOM_POTIONS)

    def test_three_of_a_kind_is_certain(self):
        rng = random.Random(1)
        for seed, potion in alchemy.RECIPES.items():
            self.assertEqual(alchemy.odds([seed] * 3), {potion: 1.0})
            self.assertEqual({alchemy.roll([seed] * 3, rng) for _ in range(50)}, {potion})

    def test_odds_add_up_and_match_real_brews(self):
        rng = random.Random(9)
        for seeds, brewed in (([ICE, ICE, FIRE], 0), ([ICE, FIRE, SUN], 0),
                              ([SUN, SUN, ICE], 4), ([SUN] * 3, 10)):
            table = alchemy.odds(seeds, brewed)
            self.assertAlmostEqual(sum(table.values()), 1.0)
            n = 12000
            seen = Counter(alchemy.roll(seeds, rng, brewed) for _ in range(n))
            self.assertLessEqual(set(seen), set(table))
            for potion, chance in table.items():
                self.assertAlmostEqual(seen[potion] / n, chance, delta=0.02,
                                       msg=(seeds, brewed, potion))

    def test_mixing_costs_certainty(self):
        two = alchemy.odds([ICE, ICE, FIRE])["frost"]
        self.assertAlmostEqual(two, 0.75 * 2 / 3 + 0.25 * 3 / 30)
        three = alchemy.odds([ICE, FIRE, SUN])["frost"]
        self.assertAlmostEqual(three, 0.5 / 3 + 0.5 * 3 / 30)

    def test_each_healing_makes_the_next_rarer(self):
        shares = [alchemy.odds([SUN] * 3, n).get("heal_potion", 0.0) for n in range(12)]
        self.assertEqual(shares[0], 1.0)
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertEqual(shares[10], 0.0)

    def test_only_three_seeds_are_accepted(self):
        for bad in ([], [ICE], [ICE, ICE], [ICE] * 4, [ICE, ICE, "heal_potion"]):
            self.assertFalse(alchemy.valid(bad))
            self.assertEqual(alchemy.odds(bad), {})


class TestPlacement(unittest.TestCase):
    def test_one_reachable_pot_per_region(self):
        for seed in (0, 5):
            for region in range(5):
                floor = alchemy.lab_floor(seed, region * 5 + 1)
                self.assertIn(floor % 5, (3, 4))
                for other in range(region * 5 + 1, region * 5 + 5):
                    self.assertEqual(alchemy.lab_floor(seed, other), floor)
                level = DungeonGenerator(seed).generate(floor)
                pots = alchemy.pots(level)
                self.assertEqual(len(pots), 1, (seed, floor))
                self.assertIn("laboratory", level.special_rooms)
                self.assertTrue(level.is_solid_tile(*pots[0]))

    def test_other_floors_have_none_and_both_floors_occur(self):
        floors = {alchemy.lab_floor(seed, 1) for seed in range(30)}
        self.assertEqual(floors, {3, 4})
        for floor in (1, 2, 6):
            self.assertEqual(alchemy.pots(DungeonGenerator(0).generate(floor)), [])


class TestInGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=99)

    @classmethod
    def tearDownClass(cls):
        cls.game.audio.shutdown()

    def setUp(self):
        game = self.game
        game.start_new_game("harcos", seed=99)
        game.load_floor(alchemy.lab_floor(99, 1))
        game.level.entities[:] = [game.player]
        game.player.identified_potions = {"heal_potion"}
        self.pot = alchemy.pots(game.level)[0]
        self.world = ((self.pot[0] + 0.5) * TILE, (self.pot[1] + 0.5) * TILE)

    def stand_beside(self, steps=1):
        level, player = self.game.level, self.game.player
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            spot = (self.world[0] + ox * TILE * steps, self.world[1] + oy * TILE * steps)
            if level.can_stand(*spot, player.radius):
                player.x, player.y = spot
                level.update_fov(*spot, force=True)
                return
        self.fail("no room beside the pot")

    def button(self, name, value=None):
        rects = self.game.hud.alchemy_rects
        return next(rect.center for rect, (action, what) in rects
                    if action == name and value in (None, what))

    def test_walk_there_with_one_click(self):
        game = self.game
        self.stand_beside()
        game.level.update_fov(game.player.x, game.player.y, force=True)
        away = next((x, y) for y in range(self.pot[1] - 4, self.pot[1] + 5)
                    for x in range(self.pot[0] - 4, self.pot[0] + 5)
                    if abs(x - self.pot[0]) + abs(y - self.pot[1]) >= 3
                    and game.level.in_bounds(x, y)
                    and game.level.can_stand((x + .5) * TILE, (y + .5) * TILE, 11)
                    # the same room, not the one behind the wall
                    and game.level.has_los((game.player.x, game.player.y),
                                           ((x + .5) * TILE, (y + .5) * TILE)))
        game.player.x, game.player.y = (away[0] + .5) * TILE, (away[1] + .5) * TILE
        self.assertIsNone(game._pot_nearby())
        game.mouse_pos = (-50, -50)
        game._click_move(self.world)
        self.assertEqual(game.pending_interaction[0], "pot")
        for _ in range(400):
            game.update(0.05)
            if game.alchemy_open:
                break
        self.assertTrue(game.alchemy_open)
        self.assertTrue(game.modal_active())

    def test_interact_key_and_closing(self):
        game = self.game
        self.stand_beside()
        for things in (game.level.items, game.level.chests, game.level.bone_piles):
            things.clear()
        game._interact_nearby()
        self.assertTrue(game.alchemy_open)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.alchemy_open)
        self.assertFalse(game.show_menu)

    def test_brewing_by_mouse(self):
        game, player = self.game, self.game.player
        self.stand_beside()
        player.inventory.update({ICE: 4, FIRE: 1})
        had = player.item_count("frost")
        game._open_alchemy()
        game.draw()
        for _ in range(4):                  # the fourth click finds no place
            game._click_alchemy(self.button("add", ICE))
        self.assertEqual(game.alchemy_slots, [ICE] * 3)
        self.assertEqual(player.item_count(ICE), 4)     # nothing spent yet
        game.draw()
        game._click_alchemy(self.button("remove"))
        self.assertEqual(len(game.alchemy_slots), 2)
        game._click_alchemy(self.button("add", ICE))
        game.draw()
        game._click_alchemy(self.button("brew"))
        self.assertEqual((player.item_count(ICE), player.item_count("frost")), (1, had + 1))
        self.assertIn("frost", player.identified_potions)
        self.assertEqual((game.alchemy_slots, game.alchemy_result), ([], "frost"))
        game.draw()
        game._click_alchemy(self.button("close"))
        self.assertFalse(game.alchemy_open)

    def test_mixture_stays_and_does_not_identify(self):
        game, player = self.game, self.game.player
        self.stand_beside()
        player.inventory.update({ICE: 4, FIRE: 2})
        game._open_alchemy()
        game.alchemy_slots = [ICE, ICE, FIRE]
        before = set(player.identified_potions)
        game._brew()
        self.assertEqual(game.alchemy_slots, [ICE, ICE, FIRE])
        self.assertEqual(set(player.identified_potions), before)
        game._brew()
        self.assertEqual(game.alchemy_slots, [])
        self.assertEqual((player.item_count(ICE), player.item_count(FIRE)), (0, 0))
        game._brew()                        # an empty pot brews nothing
        self.assertEqual(player.item_count(ICE), 0)

    def test_cannot_put_in_more_than_carried(self):
        game, player = self.game, self.game.player
        player.inventory[SUN] = 1
        game._open_alchemy()
        game.draw()
        for _ in range(3):
            game._click_alchemy(self.button("add", SUN))
        self.assertEqual(game.alchemy_slots, [SUN])
        self.assertIsNone(alchemy.brew(game.engine, player, [SUN] * 3))
        self.assertEqual(player.item_count(SUN), 1)

    def test_healing_counter_is_saved(self):
        game, player = self.game, self.game.player
        player.inventory[SUN] = 3
        alchemy.brew(game.engine, player, [SUN] * 3)
        self.assertEqual(player.brewed_healing, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, Path(folder))
            other = Game(seed=1)
            self.addCleanup(other.audio.shutdown)
            load_game_file(other, path)
        self.assertEqual(other.player.brewed_healing, 1)
        self.assertEqual(alchemy.pots(other.level), alchemy.pots(game.level))


if __name__ == "__main__":
    unittest.main()
