"""Thrown weapon durability, break cleanup and cached sphere projectile."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.config import TILE, VIEW_H, VIEW_W
from game.core.save_txt import load_game_file, save_game, serialize_game
from game.data.items import WEAPONS, thrown_durability
from game.game import Game
from game.render3d.projectile_sphere import (
    _SPHERE_CACHE,
    cached_sphere_count,
    draw_projectile_sphere,
    sphere_sprite,
)
from game.ui import hud as hud_module
from game.ui.item_examiner import examine_details
from tests.test_throwing_and_consumables import (
    advance_until_landed,
    fresh_engine,
    stationary_dummy,
)


class TestSphereProjectile(unittest.TestCase):
    def setUp(self):
        _SPHERE_CACHE.clear()

    def test_sphere_sprite_is_cached_round_and_shaded(self):
        first = sphere_sprite((196, 170, 120), 6)
        second = sphere_sprite((196, 170, 120), 6)
        self.assertIs(first, second)
        self.assertGreaterEqual(cached_sphere_count(), 1)
        surface = pygame.Surface((40, 40), pygame.SRCALPHA)
        draw_projectile_sphere(surface, 20, 20, (196, 170, 120), 8)
        # Corners stay transparent (round silhouette), centre is opaque.
        self.assertEqual(surface.get_at((1, 1)).a, 0)
        centre = surface.get_at((20, 20))
        self.assertEqual(centre.a, 255)
        # Lit upper-left and shadowed lower-right differ: it reads as a ball.
        light = surface.get_at((17, 16))
        dark = surface.get_at((24, 24))
        self.assertGreater(sum(light[:3]), sum(dark[:3]))

    def test_thrown_projectile_draws_its_own_weapon_mesh(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        level, player = game.level, game.player
        level.update_fov(player.x, player.y, radius=10, force=True)
        surface = pygame.Surface((VIEW_W, VIEW_H))
        renderer = game.renderer
        renderer._thrown_mesh_cache = {}
        thrown = SimpleNamespace(
            x=player.x, y=player.y, vx=120.0, vy=0.0, radius=6,
            color=tuple(WEAPONS["dart"].color), model_key="dart",
            ammo_key=None)
        engine_stub = SimpleNamespace(projectiles=[thrown])
        renderer._draw_projectiles_3d(surface, level, engine_stub)
        self.assertEqual(cached_sphere_count(), 0)
        self.assertEqual({key for key, _color in renderer._thrown_mesh_cache},
                         {"dart"})
        # Bow ammunition still uses its own tiny mesh.
        ammo = SimpleNamespace(
            x=player.x, y=player.y, vx=120.0, vy=0.0, radius=6,
            color=(210, 205, 190), model_key=None, ammo_key="item_dart")
        engine_stub.projectiles = [ammo]
        renderer._draw_projectiles_3d(surface, level, engine_stub)
        self.assertEqual(len(renderer._thrown_mesh_cache), 2)


class TestDurabilityAndLogs(unittest.TestCase):
    def test_warning_on_penultimate_hit_has_red_break_category_defined(self):
        _level, player, engine = fresh_engine(seed=13)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        player.add_item("dart", 1)
        player.thrown_uses["dart"] = 2
        self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertTrue(advance_until_landed(engine))
        self.assertEqual(player.thrown_uses.get("dart"), 1)
        warning = next(entry for entry in engine.log.entries
                       if "hamarosan el fog törni" in entry.text)
        self.assertEqual(warning.category, "warning")
        self.assertIn("FIGYELEM", warning.text)
        self.assertIn((240, 78, 70), hud_module.LOG_COLORS.values())
        self.assertEqual(hud_module.LOG_COLORS["break"], (240, 78, 70))

    def test_last_hit_logs_red_ELTORT_and_removes_the_weapon(self):
        level, player, engine = fresh_engine(seed=13)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        player.add_item("dart", 1)
        player.thrown_uses["dart"] = 1
        self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertEqual(player.item_count("dart"), 0)
        self.assertTrue(advance_until_landed(engine))
        breaks = [entry for entry in engine.log.entries
                  if entry.category == "break"]
        self.assertEqual(len(breaks), 1)
        self.assertIn("ELTÖRT", breaks[0].text)
        self.assertIsNone(player.thrown_uses.get("dart"))
        self.assertEqual(player.item_count("dart"), 0)
        self.assertNotIn("dart", player.weapons)
        self.assertEqual([item for item in level.items if item.key == "dart"],
                         [])
        self.assertEqual([item for item in engine.floating
                          if item.text == "ELTÖRT"][0].color, (240, 78, 70))

    def test_durability_helpers_feed_overlay_and_tooltip_values(self):
        level, player, engine = fresh_engine(seed=11)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        player.add_item("dart", 1)
        self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertTrue(advance_until_landed(engine))
        maximum = WEAPONS["dart"].durability
        self.assertEqual(thrown_durability("dart", player), (maximum - 1, maximum))
        self.assertEqual(thrown_durability("sword", player), (0, 0))
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        game.player.add_item("dart", 1)
        game.player.thrown_uses["dart"] = maximum - 1
        details = examine_details(game, "weapon", "dart")
        self.assertTrue(any(
            f"Tartósság: {maximum - 1}/{maximum}" in line
            for line in details["stats"]))
        game.show_inventory = True
        game.draw()
        self.assertIn("dart", [key for _rect, _kind, key, _name
                               in game.hud.inventory_rows])

    def test_broken_weapon_does_not_return_after_save_and_load(self):
        tmp = Path(tempfile.mkdtemp(prefix="sbd-thrown-"))
        self.addCleanup(lambda: [p.unlink(missing_ok=True)
                                 for p in tmp.glob("*")])
        game = Game(seed=4242)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=4242)
        player = game.player
        # A generated floor may already carry loot; keep only our test dart.
        game.level.items = [item for item in game.level.items
                            if item.key != "dart"]
        player.add_item("dart", 1)
        player.thrown_uses["dart"] = 1
        # Whatever the floor looks like: throw along a clear line.
        reach, (dx, dy) = max(
            (next((step - 1 for step in range(1, 5) if not game.level.can_stand(
                player.x + step * way[0] * TILE, player.y + step * way[1] * TILE, 12)), 4), way)
            for way in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        reach = min(3, max(1, reach))
        player.facing = (float(dx), float(dy))
        dummy = stationary_dummy(game.engine, player.x + dx * reach * TILE,
                                 player.y + dy * reach * TILE)
        dummy.uid = 9001
        self.assertTrue(game.engine.throw_weapon("dart", (dummy.x, dummy.y)))
        for _ in range(80):
            game.engine.update(0.02)
            if not game.engine.projectiles:
                break
        self.assertEqual(player.item_count("dart"), 0)
        self.assertFalse(any(item.key == "dart" for item in game.level.items))
        payload = serialize_game(game)
        self.assertNotIn("ITEM=dart", payload)
        path = save_game(game, slot=1, directory=tmp)
        other = Game(seed=1)
        other.start_new_game("harcos", seed=1)
        load_game_file(other, path)
        self.assertEqual(other.player.item_count("dart"), 0)
        self.assertFalse(any(item.key == "dart" for item in other.level.items))
        self.assertNotIn("dart", other.player.weapons)


if __name__ == "__main__":
    unittest.main()
