"""Tests for the shop escape, GODMODE cheat, Shift sprint and door placement."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import DOOR, FLOOR, WALL
from game.data.bestiary import make_monster
from game.data.items import WEAPONS, split_upgrade
from game.game import Game
from game.render3d.models import build_model
from game.render3d.renderer3d import Renderer3D

# SDL2 scancode slots; pygame's ScancodeWrapper reads these when indexed with
# the matching key constant.
SDL_W_SCANCODE = 26
SDL_LSHIFT_SCANCODE = 225


def held_keys(*scancodes: int):
    """A real pygame key state with the given scancodes held down."""
    state = [False] * len(pygame.key.get_pressed())
    for code in scancodes:
        state[code] = True
    return pygame.key.ScancodeWrapper(tuple(state))


def make_game(seed: int = 99, floor: int = 1) -> Game:
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    if floor != 1:
        game.load_floor(floor, intro=False)
    game.audio.muted = True
    return game


class TestShopEscape(unittest.TestCase):
    def _open_shop(self, game):
        shop = game.level.shop
        self.assertIsNotNone(shop)
        game.player.x, game.player.y = shop["keeper"]
        game._update_shop()
        self.assertTrue(game.shop_open)
        return shop

    def test_escape_closes_and_does_not_reopen_in_place(self):
        game = make_game(seed=6, floor=6)
        self._open_shop(game)
        game._on_key(pygame.K_ESCAPE)
        self.assertFalse(game.shop_open)
        self.assertFalse(game.paused)
        # Standing on the same spot must not reopen it on the next frames.
        for _ in range(20):
            game._update_shop()
        self.assertFalse(game.shop_open)

    def test_walking_away_ends_the_dismissal(self):
        game = make_game(seed=6, floor=6)
        self._open_shop(game)
        game._on_key(pygame.K_ESCAPE)
        game.player.x += TILE * 4
        game._update_shop()
        self.assertFalse(game.shop_dismissed)
        game.player.x -= TILE * 4
        game._update_shop()
        self.assertTrue(game.shop_open)

    def test_close_button_and_background_both_close(self):
        game = make_game(seed=6, floor=6)
        self._open_shop(game)
        game.draw()
        close = game.hud.shop_close_rect
        self.assertGreater(close.width, 0)
        game._on_click(close.center, 1)
        self.assertFalse(game.shop_open)

        # Leave and come back: the counter greets the hero again.
        game.player.x += TILE * 4
        game._update_shop()
        game.player.x -= TILE * 4
        game._update_shop()
        self.assertTrue(game.shop_open)
        game.draw()
        game._on_click((4, 4), 1)
        self.assertFalse(game.shop_open)
        self.assertFalse(game.paused)

    def test_movement_key_also_leaves_the_counter(self):
        game = make_game(seed=6, floor=6)
        self._open_shop(game)
        game._on_key(pygame.K_w)
        self.assertFalse(game.shop_open)


class TestGodMode(unittest.TestCase):
    def _type(self, game, text: str):
        for char in text:
            game._on_key(getattr(pygame, f"K_{char}"))

    def test_typing_godmode_toggles_the_cheat(self):
        game = make_game(seed=11)
        self._type(game, "godmode")
        self.assertTrue(game.godmode)
        self.assertTrue(game.player.godmode)
        self._type(game, "godmode")
        self.assertFalse(game.godmode)

    def test_letters_inside_a_modal_never_activate_it(self):
        game = make_game(seed=11)
        game.show_inventory = True
        self._type(game, "godmode")
        self.assertFalse(game.godmode)

    def test_hero_is_invulnerable(self):
        game = make_game(seed=11)
        self._type(game, "godmode")
        hp = game.player.hp
        dealt = game.engine.apply_damage(game.player, 500, "physical", None)
        self.assertEqual(dealt, 0)
        self.assertEqual(game.player.hp, hp)
        # Hunger and poison ticks go through the same gate.
        self.assertEqual(game.engine.apply_damage(game.player, 3, "poison", None), 0)
        self.assertEqual(game.player.hp, hp)

    def test_stamina_never_drains(self):
        game = make_game(seed=11)
        self._type(game, "godmode")
        player = game.player
        player.moving = True
        player.stamina = 1.0
        player.tick_stamina(2.0, sprinting=True)
        self.assertEqual(player.stamina, player.max_stamina)
        self.assertFalse(player.stamina_exhausted)

    def test_every_blow_deals_999(self):
        game = make_game(seed=11)
        self._type(game, "godmode")
        monster = make_monster("goblin", game.player.x + 48, game.player.y, 1)
        game.level.entities.append(monster)
        dealt = game.engine.apply_damage(monster, 2, "physical", game.player)
        self.assertEqual(dealt, 999)
        self.assertFalse(monster.alive)


class TestSprint(unittest.TestCase):
    def test_left_shift_sprints_and_drains_stamina(self):
        game = make_game(seed=5)
        player = game.player
        game._move_player(1 / 30, keys=held_keys(SDL_W_SCANCODE,
                                                SDL_LSHIFT_SCANCODE))
        self.assertTrue(player.sprinting)
        self.assertGreater(player.speed_multiplier, 1.3)
        self.assertLess(player.stamina, player.max_stamina)

    def test_without_shift_the_hero_walks(self):
        game = make_game(seed=5)
        player = game.player
        game._move_player(1 / 30, keys=held_keys(SDL_W_SCANCODE))
        self.assertFalse(player.sprinting)
        self.assertAlmostEqual(player.speed_multiplier, 1.0)

    def test_godmode_sprint_keeps_the_bar_full(self):
        game = make_game(seed=5)
        game._track_godmode_typing(ord("g"))
        for char in "odmode":
            game._track_godmode_typing(ord(char))
        self.assertTrue(game.godmode)
        player = game.player
        for _ in range(40):
            player.moving = True
            player.tick_stamina(0.5, sprinting=True)
        self.assertEqual(player.stamina, player.max_stamina)


class TestDoors(unittest.TestCase):
    def test_sideways_doorway_is_recognised(self):
        found_horizontal = found_vertical = False
        generator = DungeonGenerator(seed=991)
        for floor in range(1, 27):
            level = generator.generate(floor)
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    solid = (WALL,)
                    above = level.tile(tx, ty - 1) in solid
                    below = level.tile(tx, ty + 1) in solid
                    left = level.tile(tx - 1, ty) in solid
                    right = level.tile(tx + 1, ty) in solid
                    sideways = Renderer3D._door_sideways(level, tx, ty)
                    if above and below and not (left and right):
                        self.assertTrue(sideways)
                        found_vertical = True
                    elif left and right and not (above and below):
                        self.assertFalse(sideways)
                        found_horizontal = True
            if found_horizontal and found_vertical:
                break
        self.assertTrue(found_horizontal or found_vertical)

    def test_every_door_is_anchored_in_masonry(self):
        """No door may stand free in the open, where its frame looks turned."""
        solid = (WALL,)
        generator = DungeonGenerator(seed=4242)
        doors = 0
        for floor in range(1, 27):
            level = generator.generate(floor)
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    doors += 1
                    sides = {
                        (0, -1): level.tile(tx, ty - 1) in solid,
                        (0, 1): level.tile(tx, ty + 1) in solid,
                        (-1, 0): level.tile(tx - 1, ty) in solid,
                        (1, 0): level.tile(tx + 1, ty) in solid,
                    }
                    partner = [(ox, oy) for ox, oy in sides
                               if level.tile(tx + ox, ty + oy) == DOOR]
                    with self.subTest(floor=floor, tile=(tx, ty)):
                        if partner:
                            # Each leaf of a gate hinges on the masonry jamb
                            # opposite its partner leaf.
                            ox, oy = partner[0]
                            self.assertTrue(sides[(-ox, -oy)],
                                            f"gate leaf {(tx, ty)} has no outer jamb")
                        else:
                            self.assertTrue(
                                (sides[(0, -1)] and sides[(0, 1)])
                                or (sides[(-1, 0)] and sides[(1, 0)]),
                                f"door {(tx, ty)} stands free of any jamb")
        self.assertGreater(doors, 0)

    def test_rotated_door_frame_fills_the_sideways_gap(self):
        mesh = build_model("door").rotated_z(math.pi / 2)
        xs = [v[0] for v in mesh.vertices]
        ys = [v[1] for v in mesh.vertices]
        # The doorway now runs along Y: narrow in X, long in Y.
        self.assertLess(max(xs) - min(xs), 0.75)
        self.assertGreater(max(ys) - min(ys), 0.85)


class TestShopRoom(unittest.TestCase):
    def test_every_shop_floor_gets_a_separate_room(self):
        for floor in (6, 11, 16, 21):
            level = DungeonGenerator(seed=4242).generate(floor)
            self.assertIsNotNone(level.shop_room, f"floor {floor}")
            room = level.shop_room
            shop = level.shop
            self.assertIsNotNone(shop)
            kx, ky = shop["keeper"]
            self.assertTrue(room.contains(int(kx // TILE), int(ky // TILE)))
            # The chamber touches the start room with at most a one-tile gap.
            start = level.start_room
            gap_x = max(room.x - (start.x + start.w), start.x - (room.x + room.w))
            gap_y = max(room.y - (start.y + start.h), start.y - (room.y + room.h))
            self.assertLessEqual(max(0, gap_x) + max(0, gap_y), 1)

    def test_stock_is_large_varied_and_on_pedestals_inside_the_room(self):
        level = DungeonGenerator(seed=4242).generate(11)
        room = level.shop_room
        shop = level.shop
        self.assertGreaterEqual(len(shop["stock"]), 14)
        keys = [entry["key"] for entry in shop["stock"]]
        self.assertGreaterEqual(len(set(keys)), 14)
        for wanted in ("heal_potion", "antidote", "bread", "meat", "fruit",
                       "ration"):
            self.assertIn(wanted, keys)
        # The upgrade scroll and strength potion are never sold.
        self.assertNotIn("upgrade_scroll", keys)
        self.assertNotIn("strength_potion", keys)
        self.assertTrue(any(key in WEAPONS for key in keys))
        # Stock is capped by the room edge and every ware sits on that edge.
        edge_capacity = 2 * (room.w + room.h) - 4
        self.assertLessEqual(len(shop["stock"]), edge_capacity)
        for entry in shop["stock"]:
            tx = int(entry["x"] // TILE)
            ty = int(entry["y"] // TILE)
            self.assertTrue(room.contains(tx, ty))
            self.assertTrue(tx in (room.x, room.x + room.w - 1)
                            or ty in (room.y, room.y + room.h - 1))
            self.assertGreater(entry["price"], 0)

    def test_shop_room_is_reachable_from_the_stairs(self):
        level = DungeonGenerator(seed=4242).generate(16)
        sx, sy = int(level.start[0] // TILE), int(level.start[1] // TILE)
        seen = {(sx, sy)}
        queue = [(sx, sy)]
        solid = (WALL,)
        while queue:
            x, y = queue.pop()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) in seen or not level.in_bounds(nx, ny):
                    continue
                if level.tile(nx, ny) in solid:
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        kx, ky = level.shop["keeper"]
        self.assertIn((int(kx // TILE), int(ky // TILE)), seen)


class TestUpgradeDiversity(unittest.TestCase):
    def test_upgrades_appear_on_many_weapon_types(self):
        bases = set()
        generator = DungeonGenerator(seed=77)
        for floor in range(1, 27):
            level = generator.generate(floor)
            keys = [item.key for item in level.items]
            for chest in level.chests:
                keys.extend(chest.loot)
            for key in keys:
                base, upgrade = split_upgrade(key)
                if upgrade and base in WEAPONS:
                    bases.add(base)
        self.assertGreaterEqual(len(bases), 5, bases)


if __name__ == "__main__":
    unittest.main()
