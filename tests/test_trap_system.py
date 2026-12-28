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
from game.core import traps  # noqa: E402
from game.core.world import FLOOR, WALL, make_trap  # noqa: E402
from game.data.traps import (  # noqa: E402
    REGION_TRAPS,
    ROOM_TRAPS,
    TRAP_COUNT,
    TRAP_KEYS,
    TRAP_ORDER,
    TRAP_TYPES,
    trap_spawn_chance,
    region_of,
    trap_spawn_table,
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

EXPECTED_REGIONS = {
    "sewers": {"chilling", "shocking", "toxic_gas", "worn_dart", "alarm", "ooze",
               "confusion_gas", "flock", "summoning", "teleportation", "gateway"},
    "prison": {"chilling", "shocking", "toxic_gas", "burning", "poison_dart", "alarm",
               "ooze", "gripping", "confusion_gas", "flock", "summoning",
               "teleportation", "gateway", "geyser"},
    "caves": {"burning", "poison_dart", "frost", "storm", "corrosive_gas", "gripping",
              "rockfall", "guardian", "confusion_gas", "summoning", "warping",
              "pitfall", "gateway", "geyser"},
    "dwarven": {"frost", "storm", "corrosive_gas", "blazing", "disintegration",
                "rockfall", "flashing", "guardian", "weakening", "disarming",
                "summoning", "warping", "cursing", "pitfall", "distortion", "gateway",
                "geyser"},
}
EXPECTED_REGIONS["hell"] = EXPECTED_REGIONS["dwarven"] | {"grim"}


class TestTrapRoster(unittest.TestCase):
    def test_exactly_the_31_wiki_traps_are_registered(self):
        self.assertEqual(TRAP_COUNT, 31)
        self.assertEqual(len(TRAP_ORDER), 31)
        self.assertEqual(len(set(TRAP_ORDER)), 31)
        self.assertEqual(set(TRAP_ORDER), EXPECTED_KEYS)
        self.assertEqual(set(TRAP_KEYS), EXPECTED_KEYS)
        self.assertEqual(set(TRAP_TYPES), EXPECTED_KEYS)

    def test_every_region_has_its_own_table(self):
        for zone, keys in EXPECTED_REGIONS.items():
            self.assertEqual(set(REGION_TRAPS[zone]), keys, zone)
        tables = [frozenset(table.items()) for table in REGION_TRAPS.values()]
        self.assertEqual(len(set(tables)), 5)
        for key, data in TRAP_TYPES.items():
            self.assertTrue(data.name and data.description and data.palette, key)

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
            self.assertAlmostEqual(
                math.fsum(trap_spawn_chance(floor, key) for key in TRAP_KEYS), 1.0, places=9)
            for key, weight in trap_spawn_table(floor):
                self.assertGreaterEqual(floor, TRAP_TYPES[key].min_depth, key)
                self.assertGreater(weight, 0.0)

    def test_the_first_floor_only_has_worn_darts(self):
        self.assertEqual(trap_spawn_table(1), [("worn_dart", 1.0)])

    def test_weighted_pick_stays_in_the_region(self):
        for floor, zone in ((2, "sewers"), (7, "prison"), (12, "caves"), (17, "dwarven"),
                            (22, "hell")):
            rng = random.Random(9000 + floor)
            seen = {weighted_trap_key(rng, floor) for _ in range(900)}
            self.assertEqual(seen, EXPECTED_REGIONS[zone], floor)
            tight = {weighted_trap_key(rng, floor, False) for _ in range(400)}
            self.assertFalse(any(TRAP_TYPES[key].open_ground for key in tight), floor)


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
                allowed = {key for key, _weight in trap_spawn_table(floor)} | set(
                    ROOM_TRAPS[region_of(floor)])
                self.assertIn(trap.key, allowed, (floor, trap.key))
                if not TRAP_TYPES[trap.key].hidden:
                    self.assertTrue(trap.revealed, (floor, trap.key))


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

    def _scene(self, seed):
        game = Game(seed=seed)
        game.start_new_game("harcos", seed=seed)
        game.level.traps.clear()
        game.level.hazards.clear()
        return game.level, game.engine, game.player

    def test_a_wall_hides_a_trap_and_steps_may_reveal_it(self):
        level, engine, player = self._scene(322)
        ptx, pty = int(player.x // TILE), int(player.y // TILE)
        level.set_tile(ptx + 1, pty, WALL)
        trap = make_trap("alarm", (ptx + 2.5) * TILE, (pty + 0.5) * TILE)
        level.traps.append(trap)
        engine.rng = random.Random(1)
        for _ in range(60):
            level.trap_step = None          # as if the hero had just stepped here
            traps.notice(level, engine)
        self.assertFalse(trap.revealed)

        level.set_tile(ptx + 1, pty, FLOOR)
        engine.log.clear()
        looks = 0
        while not trap.revealed and looks < 60:
            level.trap_step = None
            traps.notice(level, engine)
            looks += 1
        self.assertTrue(trap.revealed)
        self.assertEqual(trap.state, "discovered")
        self.assertTrue(any("Csapdát fedezel fel" in entry.text
                            for entry in engine.log.entries))

    def test_standing_still_does_not_find_anything(self):
        level, engine, player = self._scene(322)
        trap = make_trap("alarm", player.x + 2 * TILE, player.y)
        level.traps.append(trap)
        level.trap_step = (int(player.x // TILE), int(player.y // TILE))
        for _ in range(200):
            traps.notice(level, engine)
        self.assertFalse(trap.revealed)

    def test_trigger_and_flash_decay(self):
        level, engine, player = self._scene(321)
        trap = make_trap("weakening", player.x, player.y)
        level.traps.append(trap)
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
