"""Focused tests for the 31-type trap system.

The spawn table is the contract between the data module, the dungeon
generator and the renderer: every floor must distribute exactly 100% of its
chance over traps whose ``min_depth`` has been reached, and no generated trap
may violate that gate.  The three visual states are tested through the real
world update loop, not only through the ``Trap.state`` property.
"""

import ast
import inspect
import math
import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import FLOOR, WALL, Trap  # noqa: E402
from game.data.traps import (  # noqa: E402
    TRAP_COUNT,
    TRAP_KEYS,
    TRAP_ORDER,
    TRAP_TYPES,
    trap_spawn_chance,
    trap_spawn_table,
    trap_total_weight,
    weighted_trap_key,
)
from game.game import Game  # noqa: E402
from game.render3d import trap_models  # noqa: E402
from game.render3d.models import build_model  # noqa: E402
from game.render3d.trap_models import TRAP_BUILDERS  # noqa: E402


EXPECTED_KEYS = {
    "burning", "blazing", "chilling", "frost", "shocking", "storm",
    "confusion_gas", "toxic_gas", "corrosive_gas",
    "flock", "alarm", "guardian", "summoning", "distortion",
    "disarming", "teleportation", "warping",
    "gripping", "flashing", "gateway",
    "worn_dart", "poison_dart", "disintegration", "grim",
    "explosive", "geyser", "ooze", "pitfall", "rockfall",
    "cursing", "weakening",
}

EXPECTED_MIN_DEPTH = {
    "burning": 1, "blazing": 6, "chilling": 1, "frost": 6,
    "shocking": 1, "storm": 11,
    "confusion_gas": 1, "toxic_gas": 1, "corrosive_gas": 11,
    "flock": 1, "alarm": 1, "guardian": 11, "summoning": 6,
    "distortion": 16,
    "disarming": 11, "teleportation": 6, "warping": 16,
    "gripping": 6, "flashing": 11, "gateway": 21,
    "worn_dart": 1, "poison_dart": 1, "disintegration": 16, "grim": 16,
    "explosive": 6, "geyser": 6, "ooze": 1, "pitfall": 11,
    "rockfall": 11, "cursing": 11, "weakening": 6,
}


def make_trap(key: str, x: float = 0.0, y: float = 0.0) -> Trap:
    data = TRAP_TYPES[key]
    return Trap(x, y, data.key, data.name, data.dice, data.save_dc,
                data.damage_type, data.status_key, effect=data.effect)


class TestTrapRoster(unittest.TestCase):
    def test_exactly_the_31_wiki_traps_are_registered(self):
        self.assertEqual(TRAP_COUNT, 31)
        self.assertEqual(len(TRAP_ORDER), 31)
        self.assertEqual(len(set(TRAP_ORDER)), 31)
        self.assertEqual(set(TRAP_ORDER), EXPECTED_KEYS)
        self.assertEqual(set(TRAP_KEYS), EXPECTED_KEYS)
        self.assertEqual(set(TRAP_TYPES), EXPECTED_KEYS)

    def test_min_depth_and_weight_table(self):
        for key, expected_depth in EXPECTED_MIN_DEPTH.items():
            data = TRAP_TYPES[key]
            self.assertEqual(data.min_depth, expected_depth, key)
            self.assertGreater(data.weight, 0.0, key)
            self.assertIn(data.trend, {"early", "late", "flat", "peak"}, key)
            self.assertTrue(data.name, key)
            self.assertTrue(data.description, key)
            self.assertTrue(data.palette, key)
            for color in (data.frame, *data.palette):
                self.assertEqual(len(color), 3, key)
                self.assertTrue(all(0 <= channel <= 255 for channel in color), key)

    def test_every_trap_has_a_flat_model(self):
        signatures = set()
        for key in TRAP_KEYS:
            data = TRAP_TYPES[key]
            self.assertIn(key, TRAP_BUILDERS)
            mesh = build_model(f"trap_{key}", data.color)
            self.assertGreater(len(mesh.vertices), 0, key)
            self.assertGreater(len(mesh.faces), 0, key)

            width, depth, height = mesh.bounds()
            self.assertGreaterEqual(width, 0.20, key)
            self.assertLessEqual(width, 0.30, key)
            self.assertGreaterEqual(depth, 0.20, key)
            self.assertLessEqual(depth, 0.30, key)
            self.assertLess(height, 0.30, key)

            face_colors = {face.color for face in mesh.faces}
            self.assertTrue(face_colors, key)
            self.assertTrue(all(len(color) == 3 and
                                all(0 <= channel <= 255 for channel in color)
                                for color in face_colors), key)

            signatures.add((len(mesh.vertices), len(mesh.faces),
                            tuple(round(value, 3) for value in mesh.bounds()),
                            frozenset(face_colors)))
        self.assertEqual(len(signatures), 31)

    def test_emblems_draw_only_from_their_palette(self):
        """No emblem may smuggle in an off-palette RGB literal."""
        tree = ast.parse(inspect.getsource(trap_models))
        functions = {node.name: node for node in tree.body
                     if isinstance(node, ast.FunctionDef)}
        for key in TRAP_KEYS:
            function = functions.get(f"_{key}")
            self.assertIsNotNone(function, key)
            palette_len = len(TRAP_TYPES[key].palette)
            for node in ast.walk(function):
                if (isinstance(node, ast.Tuple) and len(node.elts) == 3
                        and all(isinstance(element, ast.Constant)
                                and isinstance(element.value, int)
                                and not isinstance(element.value, bool)
                                for element in node.elts)):
                    self.fail(f"{key}: hardcoded RGB {ast.unparse(node)}")
                if (isinstance(node, ast.Subscript)
                        and isinstance(node.value, ast.Name)
                        and node.value.id == "p"
                        and isinstance(node.slice, ast.Constant)
                        and isinstance(node.slice.value, int)):
                    self.assertGreaterEqual(node.slice.value, 0, key)
                    self.assertLess(node.slice.value, palette_len, key)

    def test_models_are_cached(self):
        for key in ("burning", "gateway", "weakening"):
            data = TRAP_TYPES[key]
            first = build_model(f"trap_{key}", data.color)
            second = build_model(f"trap_{key}", data.color)
            self.assertIs(first, second, key)

    def test_legacy_tengu_spike_stays_outside_the_31_table(self):
        self.assertIn("spike", TRAP_BUILDERS)
        self.assertNotIn("spike", TRAP_TYPES)
        for source in (TRAP_ORDER, TRAP_KEYS):
            self.assertNotIn("spike", source)


class TestSpawnTable(unittest.TestCase):
    def test_chances_sum_to_one_on_every_floor(self):
        for floor in range(1, 27):
            table = trap_spawn_table(floor)
            self.assertTrue(table, f"{floor}. szint: üres spawn-tábla")
            total = trap_total_weight(floor)
            self.assertGreater(total, 0.0, floor)
            self.assertAlmostEqual(
                math.fsum(weight for _key, weight in table), total,
                places=10, msg=f"{floor}. szint",
            )
            self.assertAlmostEqual(
                math.fsum(trap_spawn_chance(floor, key) for key in TRAP_KEYS),
                1.0, places=12, msg=f"{floor}. szint",
            )
            for key, weight in table:
                data = TRAP_TYPES[key]
                self.assertGreaterEqual(floor, data.min_depth, key)
                self.assertGreater(weight, 0.0, key)
                self.assertAlmostEqual(weight, data.weight_at(floor), places=12)
                self.assertAlmostEqual(
                    trap_spawn_chance(floor, key), weight / total, places=12,
                )

    def test_no_trap_has_chance_before_its_min_depth(self):
        for key in TRAP_KEYS:
            data = TRAP_TYPES[key]
            for floor in range(1, data.min_depth):
                self.assertEqual(data.weight_at(floor), 0.0, (key, floor))
                self.assertEqual(trap_spawn_chance(floor, key), 0.0, (key, floor))
                self.assertNotIn(key, {name for name, _ in trap_spawn_table(floor)})
            # At the starting floor the full base weight is active.
            self.assertAlmostEqual(data.weight_at(data.min_depth), data.weight,
                                   places=12, msg=key)
            self.assertGreater(trap_spawn_chance(data.min_depth, key), 0.0, key)

    def test_weight_trends_match_their_direction(self):
        for key in TRAP_KEYS:
            data = TRAP_TYPES[key]
            floors = range(data.min_depth, 27)
            weights = [data.weight_at(floor) for floor in floors]
            if data.trend == "early":
                for before, after in zip(weights, weights[1:]):
                    self.assertGreaterEqual(before, after, key)
            elif data.trend == "late":
                for before, after in zip(weights, weights[1:]):
                    self.assertLessEqual(before, after, key)
            elif data.trend == "flat":
                for weight in weights:
                    self.assertAlmostEqual(weight, data.weight, places=12, msg=key)

    def test_weighted_pick_only_returns_available_traps(self):
        for floor in (1, 2, 6, 11, 16, 21, 26):
            available = {key for key, _weight in trap_spawn_table(floor)}
            rng = random.Random(9000 + floor)
            for _ in range(400):
                self.assertIn(weighted_trap_key(rng, floor), available, floor)

    def test_all_31_traps_are_available_from_floor_21(self):
        self.assertEqual(len(trap_spawn_table(21)), 31)
        for key in TRAP_KEYS:
            self.assertGreater(trap_spawn_chance(21, key), 0.0, key)


class TestDepthSpawning(unittest.TestCase):
    def test_generated_traps_never_precede_their_min_depth(self):
        from game.data.zones import BOSS_FLOORS
        generator = DungeonGenerator(seed=1234)
        for floor in range(1, 27):
            level = generator.generate(floor)
            if floor in BOSS_FLOORS:
                # Strict zero-trap rule on EVERY boss floor.
                self.assertEqual(level.traps, [], floor)
                continue
            self.assertTrue(level.traps, f"{floor}. szint: nincs csapda")
            # SPD's minefields, burnt rooms and weak floors bring their own.
            themed = [room for room in (*level.rooms, *level.secret_rooms)
                      if room.shape in ("minefield", "burned", "secret_summoning")
                      or room is level.special_rooms.get("weak_floor")]
            for trap in level.traps:
                self.assertIn(trap.key, TRAP_TYPES, (floor, trap.key))
                if any(room.contains(int(trap.x // 32), int(trap.y // 32))
                       for room in themed):
                    continue
                data = TRAP_TYPES[trap.key]
                self.assertGreaterEqual(floor, data.min_depth, (floor, trap.key))
                self.assertGreater(data.weight_at(floor), 0.0, (floor, trap.key))

    def test_floor_one_only_uses_starting_traps(self):
        level = DungeonGenerator(seed=42).generate(1)
        self.assertTrue(level.traps)
        weak = level.special_rooms.get("weak_floor")
        for trap in level.traps:
            if weak is None or not weak.contains(int(trap.x // 32), int(trap.y // 32)):
                self.assertEqual(TRAP_TYPES[trap.key].min_depth, 1, trap.key)


class TestTrapStates(unittest.TestCase):
    def test_state_property_transitions(self):
        trap = make_trap("burning")
        self.assertEqual(trap.state, "undiscovered")
        trap.revealed = True
        self.assertEqual(trap.state, "discovered")
        trap.armed = False
        self.assertEqual(trap.state, "triggered")
        trap.revealed = False
        self.assertEqual(trap.state, "triggered")

    def test_wall_blocks_proximity_discovery_and_log(self):
        game = Game(seed=322)
        game.start_new_game("harcos", seed=322)
        level, engine, player = game.level, game.engine, game.player
        level.traps.clear()
        level.hazards.clear()

        ptx, pty = int(player.x // TILE), int(player.y // TILE)
        level.set_tile(ptx + 1, pty, WALL)
        trap = make_trap("alarm", (ptx + 2.0) * TILE, (pty + 0.5) * TILE)
        level.traps.append(trap)
        engine.log.clear()

        level.update_environment(0.016, engine)
        self.assertFalse(trap.revealed)
        self.assertEqual(trap.state, "undiscovered")
        self.assertFalse(any("Csapdát fedezel fel" in entry.text
                             for entry in engine.log.entries))

        level.set_tile(ptx + 1, pty, FLOOR)
        level.update_environment(0.016, engine)
        self.assertTrue(trap.revealed)
        self.assertEqual(trap.state, "discovered")
        self.assertTrue(any("Csapdát fedezel fel" in entry.text
                            for entry in engine.log.entries))

    def test_proximity_reveal_then_trigger_and_flash_decay(self):
        game = Game(seed=321)
        game.start_new_game("harcos", seed=321)
        level, engine, player = game.level, game.engine, game.player
        level.traps.clear()
        level.hazards.clear()

        trap = make_trap("alarm", player.x + 2.0 * TILE, player.y)
        level.traps.append(trap)
        self.assertEqual(trap.state, "undiscovered")

        level.update_environment(0.016, engine)
        self.assertTrue(trap.revealed)
        self.assertTrue(trap.armed)
        self.assertEqual(trap.state, "discovered")
        self.assertEqual(trap.trigger_anim, 0.0)

        trap.x, trap.y = player.x, player.y
        level.update_environment(0.016, engine)
        self.assertFalse(trap.armed)
        self.assertTrue(trap.revealed)
        self.assertEqual(trap.state, "triggered")
        self.assertAlmostEqual(trap.trigger_anim, 0.75, places=6)

        level.update_environment(0.25, engine)
        self.assertAlmostEqual(trap.trigger_anim, 0.50, places=6)
        level.update_environment(0.60, engine)
        self.assertEqual(trap.trigger_anim, 0.0)
        self.assertEqual(trap.state, "triggered")


if __name__ == "__main__":
    unittest.main()
