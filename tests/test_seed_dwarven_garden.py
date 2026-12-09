"""Tests for the dwarven city, fire/vegetation rules, model fixes and helpers."""

from __future__ import annotations

import math
import random
import unittest

from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.core.world import (
    Bookshelf, FLOOR, STATUE, Vegetation, WALL, DOOR,
)
from game.data.bestiary import make_monster
from game.render3d.models import (
    build_model, build_player_parts, build_tall_grass, build_weapon_in_hand,
)
from game.render3d.models import _shield_overlay


class DwarvenCityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.floors = {floor: DungeonGenerator(4242).generate(floor)
                      for floor in range(16, 21)}

    def test_carpets_and_gold_trim_exist(self):
        for floor, level in self.floors.items():
            self.assertGreater(len(level.carpets), 40, f"floor {floor}")
            self.assertIn("hall", set(level.carpets.values()))
            self.assertIn("runner", set(level.carpets.values()))

    def test_carpets_never_cover_stairs(self):
        for level in self.floors.values():
            stair_tiles = {(int(level.stairs[0] // 32), int(level.stairs[1] // 32)),
                           (int(level.stairs_up[0] // 32), int(level.stairs_up[1] // 32))}
            self.assertFalse(stair_tiles & set(level.carpets))

    def test_statues_are_solid_but_see_through(self):
        level = self.floors[16]
        self.assertTrue(level.statues, "the city needs small dwarf statues")
        for tx, ty in level.statues:
            self.assertEqual(level.tile(tx, ty), STATUE)
            self.assertFalse(level.can_stand((tx + 0.5) * 32, (ty + 0.5) * 32, 11))
            self.assertFalse(level.blocks_sight(tx, ty))

    def test_statues_never_stand_in_a_doorway(self):
        for level in self.floors.values():
            for tx, ty in level.statues:
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    self.assertNotEqual(level.tile(tx + ox, ty + oy), DOOR)

    def test_library_has_wall_mounted_shelves(self):
        level = self.floors[17]
        self.assertIsNotNone(level.library_room)
        self.assertGreaterEqual(len(level.bookshelves), 4)
        for shelf in level.bookshelves:
            self.assertEqual(level.tile(shelf.tx, shelf.ty), WALL)
            self.assertTrue(shelf.ox or shelf.oy)

    def test_broken_walls_are_varied(self):
        for level in self.floors.values():
            self.assertGreaterEqual(len(level.broken_walls), 8)
            self.assertGreater(len({variant for _tx, _ty, variant in level.broken_walls}), 1)

    def test_vegetation_is_clumped_and_off_stairs(self):
        level = self.floors[16]
        self.assertGreaterEqual(len(level.vegetation), 8)
        for veg in level.vegetation:
            self.assertIn((veg.tx, veg.ty), level.vegetation_blocks)
            self.assertGreater(level.tile(veg.tx, veg.ty), -1)
            self.assertEqual(level.tile(veg.tx, veg.ty), FLOOR)


class FakeFireEngine:
    def __init__(self, entities):
        self.entities = entities
        self.rng = random.Random(7)
        self.damaged = []
        self.statuses = []

    def all_entities(self):
        return [entity for entity in self.entities if entity.alive]

    def apply_damage(self, target, amount, damage_type, attacker=None,
                     show=True, category="damage"):
        self.damaged.append((target, amount, damage_type))

    def try_status(self, target, key, *, dc=13, stat="CON", quiet=False):
        self.statuses.append((target, key))


class FireAndVegetationTests(unittest.TestCase):
    def _level(self):
        return DungeonGenerator(4242).generate(16)

    def test_burning_shelf_ignites_a_creature_touching_it(self):
        level = self._level()
        shelf = Bookshelf(tx=10, ty=10, ox=0.0, oy=1.0, burning=10.0)
        level.bookshelves = [shelf]
        wx, wy = shelf.world
        rat = make_monster("rat", wx, wy, 16)
        engine = FakeFireEngine([rat])
        level.update_fires(0.30, engine)
        self.assertTrue(engine.damaged)
        self.assertIn((rat, "burn"), engine.statuses)

    def test_fire_immune_demon_does_not_catch_fire(self):
        level = self._level()
        shelf = Bookshelf(tx=10, ty=10, ox=0.0, oy=1.0, burning=10.0)
        level.bookshelves = [shelf]
        wx, wy = shelf.world
        demon = make_monster("demon", wx, wy, 22)
        demon.fire_immune = True
        engine = FakeFireEngine([demon])
        level.update_fires(0.30, engine)
        self.assertFalse(engine.damaged)
        self.assertFalse(engine.statuses)

    def test_grass_burns_slowly_and_turns_to_ash(self):
        level = self._level()
        level.vegetation = [Vegetation(tx=5, ty=5, burning=0.4)]
        level.vegetation_blocks = {(5, 5)}
        engine = FakeFireEngine([])
        level.update_fires(0.25, engine)
        self.assertGreater(level.vegetation[0].burning, 0.0)
        level.update_fires(0.30, engine)
        self.assertTrue(level.vegetation[0].charred)
        self.assertNotIn((5, 5), level.vegetation_blocks)

    def test_vegetation_hides_the_hero_with_thirty_percent(self):
        level = self._level()
        level.vegetation_blocks = {(9, 9)}
        player = Player(9.5 * 32, 9.5 * 32, "harcos")
        engine = CombatEngine(level, player, CombatLog(), seed=3)
        monster = make_monster("rat", 9.5 * 32, 9.5 * 32, 16)
        # Sharing the hero's own grass tile is direct contact: never hidden.
        self.assertFalse(engine._vegetation_hides_player(monster))
        monster.x = 12.5 * 32
        monster.y = 9.5 * 32
        engine.rng.random = lambda: 0.10
        self.assertTrue(engine._vegetation_hides_player(monster))
        engine.rng.random = lambda: 0.90
        self.assertFalse(engine._vegetation_hides_player(monster))

    def test_seed_viewer_reports_artificial_problems(self):
        from helper.seed_map_viewer import find_anomalies
        level = DungeonGenerator(4242).generate(16)
        sx, sy = int(level.stairs[0] // 32), int(level.stairs[1] // 32)
        level.carpets[(sx, sy)] = "hall"
        level.tiles[sy][sx] = STATUE
        level.statues.append((sx, sy))
        labels = {issue["label"] for issue in find_anomalies(level)}
        self.assertIn("szőnyeg a lépcsőn", labels)
        self.assertIn("szobor a lépcsőn", labels)


class ModelFixTests(unittest.TestCase):
    def test_round_shield_is_lifted_off_the_floor(self):
        mesh = build_model("item_round_shield", (130, 100, 60))
        _x, _y, max_z = mesh.bounds()
        min_z = min(vertex[2] for vertex in mesh.vertices)
        self.assertGreater(min_z, 0.0)
        self.assertLess(max_z, 0.95)

    def test_worn_round_shield_sits_on_the_left_arm(self):
        shield = _shield_overlay("round_shield")
        self.assertIsNotNone(shield)
        xs = [v[0] for v in shield.vertices]
        zs = [v[2] for v in shield.vertices]
        self.assertLess(max(xs), -0.05)
        self.assertGreater(min(zs), 0.20)
        self.assertLess(max(zs), 0.95)

    def test_held_weapons_are_gripped_at_the_palm(self):
        for key in ("sword", "battle_axe", "flail", "spear", "greatsword", "bow"):
            mesh = build_weapon_in_hand(key, (190, 190, 190))
            min_z = min(v[2] for v in mesh.vertices)
            max_z = max(v[2] for v in mesh.vertices)
            self.assertLessEqual(min_z, 0.02, key)
            self.assertGreater(max_z, 0.18, key)

    def test_every_armour_except_cloth_has_pauldrons(self):
        def shoulder_vertices(armor: str) -> int:
            parts = build_player_parts("player_harcos", (90, 90, 120),
                                       (60, 60, 90), armor, None)
            torso = parts["torso"][0]
            return sum(1 for x, _y, z in torso.vertices
                       if abs(x) > 0.33 and z > 0.80)

        self.assertEqual(shoulder_vertices("cloth"), 0)
        for armor in ("robes", "leather", "studded", "chain", "scale", "plate"):
            self.assertGreater(shoulder_vertices(armor), 0, armor)

    def test_tall_grass_is_character_high_and_cheap(self):
        mesh = build_tall_grass((74, 104, 54), 1.05)
        _x, _y, max_z = mesh.bounds()
        self.assertGreater(max_z, 0.95)
        # Five blades plus the low base: 35 faces.  The old 60-face clump spent
        # 25 faces on seed heads that were sub-pixel past a couple of tiles.
        self.assertGreaterEqual(len(mesh.faces), 30)
        self.assertLessEqual(len(mesh.faces), 40)
        self.assertGreaterEqual(len(mesh.vertices), 20)

    def test_detailed_models_have_real_geometry(self):
        for key, minimum in (("dwarf_statue", 150), ("bookshelf", 160),
                             ("bookshelf_burning", 250), ("chest", 40),
                             ("well", 80)):
            mesh = build_model(key, (120, 90, 60))
            self.assertGreaterEqual(len(mesh.faces), minimum, key)


if __name__ == "__main__":
    unittest.main()
