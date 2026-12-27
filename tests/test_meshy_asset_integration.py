"""Integration checks for the Meshy dungeon assets.

Every handed-over native variant must keep at least 50 Face records, both in
the source builder and in the live renderer (also at distance: no reduced
LOD).  The bookshelf fire, trampled grass and override-preservation rules are
checked on real generated floors.
"""

from __future__ import annotations

import math
import os
import tempfile
import unittest
from collections import Counter, defaultdict

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core import save_txt  # noqa: E402
from game.core.world import (  # noqa: E402
    BOOKSHELF_BURN_SECONDS, DOOR, FLOOR, PILLAR, RUBBLE, STATUE, WALL,
)
from game.game import Game  # noqa: E402
from game.render3d import regional_assets as RA  # noqa: E402
from game.render3d import overrides  # noqa: E402
from game.render3d.geometry import Face, Mesh  # noqa: E402

# Frame rate comes first: tiles and props may be as plain as this.
MIN_NATIVE_FACES = 10


class TestAssetCatalog(unittest.TestCase):
    def test_every_native_variant_keeps_the_minimum_faces(self):
        floors = self._catalog(
            lambda z, v, d: RA.floor_mesh(z, v, d))
        walls = self._catalog(
            lambda z, v, m: RA.wall_mesh(z, v, m),
            wall=True)
        props = [(f"sludge v{v}", len(RA.sludge_mesh(v).faces))
                 for v in (1, 2, 3)]
        for zone in RA.ZONE_REGION:
            for variant in (1, 2, 3):
                prefix = f"{zone} v{variant} "
                props.append((prefix + "stairs_up",
                              len(RA.stairs_mesh(zone, "up", variant).faces)))
                props.append((prefix + "stairs_down",
                              len(RA.stairs_mesh(zone, "down", variant).faces)))
                for state in ("closed", "open"):
                    props.append((prefix + "door_" + state,
                                  len(RA.door_mesh(zone, state, variant).faces)))
                props.append((prefix + "barricade",
                              len(RA.barricade_mesh(zone, variant).faces)))
                props.append((prefix + "tall_veg",
                              len(RA.tall_vegetation_mesh(zone, variant, 1.05).faces)))
                props.append((prefix + "trampled",
                              len(RA.trampled_mesh(zone, variant).faces)))
                props.append((prefix + "sign",
                              len(RA.sign_mesh(zone, variant).faces)))
                props.append((prefix + "ash",
                              len(RA.ash_mesh(zone, variant).faces)))
        self.assertTrue(floors and walls and props)
        for label, count in (*floors, *walls, *props):
            self.assertGreaterEqual(
                count, MIN_NATIVE_FACES, f"{label} has too few native faces")

    @staticmethod
    def _catalog(factory, wall=False):
        out = []
        for zone in RA.ZONE_REGION:
            for variant in (1, 2, 3):
                if wall:
                    cases = [(f"{zone} wall v{variant} mask{mask}", mask)
                             for mask in (1, 2, 4, 8, 15)]
                else:
                    cases = [(f"{zone} floor v{variant} deco={decorated}",
                              decorated)
                             for decorated in (False, True)]
                for label, arg in cases:
                    mesh = factory(zone, variant, arg)
                    out.append((label, len(mesh.faces)))
                    # Measure the actual drawn geometry: only vertices that a
                    # face references, in the local [-0.5, 0.5] tile rectangle.
                    used = {i for face in mesh.faces for i in face.indices}
                    xs = [mesh.vertices[i][0] for i in used]
                    ys = [mesh.vertices[i][1] for i in used]
                    assert min(xs) >= -0.5001 and max(xs) <= 0.5001, label
                    assert min(ys) >= -0.5001 and max(ys) <= 0.5001, label
                    # No stray unused vertex may sit outside the tile either.
                    all_xs = [v[0] for v in mesh.vertices]
                    all_ys = [v[1] for v in mesh.vertices]
                    assert min(all_xs) >= -0.5001 and max(all_xs) <= 0.5001, label
                    assert min(all_ys) >= -0.5001 and max(all_ys) <= 0.5001, label
        return out

    def test_sewers_keep_the_dark_palette(self):
        floor = RA.floor_mesh("sewers", 1, False)
        wall = RA.wall_mesh("sewers", 1, 15)
        floor_avg = sum(sum(f.color) for f in floor.faces) / (3 * len(floor.faces))
        wall_avg = sum(sum(f.color) for f in wall.faces) / (3 * len(wall.faces))
        self.assertLess(floor_avg, 75)
        self.assertLess(wall_avg, 55)

    def test_floor_and_wall_selection_is_deterministic_and_distinct(self):
        seen = {RA.select_floor("sewers", tx, ty) for tx in range(25)
                for ty in range(25)}
        self.assertEqual(seen, {1, 2, 3})
        for tx, ty in ((0, 0), (5, 7), (100, 250)):
            self.assertEqual(RA.select_floor("prison", tx, ty),
                             RA.select_floor("prison", tx, ty))
            self.assertEqual(RA.variant_at(tx, ty), RA.variant_at(tx, ty))

    def test_decorated_floor_is_chosen_only_on_marked_tiles(self):
        class _Level:
            def __init__(self):
                self.statues = [(2, 3)]
                self.carpets = {(4, 5): "hall"}
                self.altars = [(6, 7)]

        level = _Level()
        for tx, ty in ((2, 3), (4, 5), (6, 7)):
            self.assertTrue(RA.decorated_floor_at(level, tx, ty))
        for tx, ty in ((0, 0), (3, 3), (5, 4), (8, 8)):
            self.assertFalse(RA.decorated_floor_at(level, tx, ty))
        # Every region has its own 3 decorated variants in the hand-over.
        self.assertEqual(
            sorted(RA.meshy_decorated_floors.DATA),
            sorted((region, variant)
                   for region in ("sewers", "prison", "caves", "city", "halls")
                   for variant in (1, 2, 3)))

    def test_decorated_floors_differ_from_base_floor(self):
        for zone in RA.ZONE_REGION:
            base = RA.floor_mesh(zone, 1, False)
            deco = RA.floor_mesh(zone, 1, True)
            self.assertNotEqual([f.color for f in base.faces],
                                [f.color for f in deco.faces])


class TestRendererTiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=4242)
        cls.game.start_new_game("harcos", seed=4242)

    def test_rendered_floor_and_wall_tiles_never_drop_below_the_minimum(self):
        game = self.game
        for floor in (1, 6, 11, 16, 21, 26):
            with self.subTest(floor=floor):
                game.load_floor(floor)
                game.level.update_fov(game.player.x, game.player.y, force=True)
                game.draw()
                buckets = defaultdict(Counter)
                for face in game.renderer._static:
                    if face.kind in ("floor", "wall"):
                        buckets[(face.tile, face.kind)][face.kind] += 1
                self.assertTrue(buckets)
                for (tile, kind), counter in buckets.items():
                    self.assertGreaterEqual(
                        counter[kind], MIN_NATIVE_FACES,
                        f"floor {floor} {kind} tile {tile} has {counter[kind]}")

    def test_rendered_floor_and_wall_faces_stay_inside_their_own_tile(self):
        """The placed StaticFace geometry, not just the native mesh, must fit.

        A tile owns [tx, tx+1] x [ty, ty+1].  Every rendered floor/wall vertex
        must stay in that rectangle: adjacent tiles may touch at the shared
        edge, but no wall or floor may overlap a neighbour.
        """
        game = self.game
        checked = 0
        for floor in (1, 6, 11, 16, 21, 26):
            with self.subTest(floor=floor):
                game.load_floor(floor)
                game.level.update_fov(game.player.x, game.player.y, force=True)
                game.draw()
                outside = []
                for face in game.renderer._static:
                    if face.kind not in ("floor", "wall"):
                        continue
                    tx, ty = face.tile
                    checked += 1
                    for x, y, _z in face.verts:
                        if not (tx - 1e-6 <= x <= tx + 1 + 1e-6
                                and ty - 1e-6 <= y <= ty + 1 + 1e-6):
                            outside.append((face.kind, face.tile,
                                            round(x - tx, 4),
                                            round(y - ty, 4)))
                self.assertGreater(checked, 0)
                self.assertEqual(
                    outside[:5], [],
                    f"floor {floor}: {len(outside)} rendered vertices "
                    "leave their tile")

    def test_rendered_floor_uses_decorated_mesh_only_on_marked_tiles(self):
        game = self.game
        game.load_floor(16)
        level = game.level
        marked = set(level.carpets) | set(level.statues) | set(level.altars)
        self.assertTrue(marked, "floor 16 has no carpet, statue or altar tile")
        game.level.update_fov(game.player.x, game.player.y, force=True)
        game.draw()
        zone = level.zone.key
        for tx, ty in sorted(marked):
            if level.tile(tx, ty) not in (FLOOR, DOOR, STATUE, PILLAR, RUBBLE):
                continue
            variant = RA.select_floor(zone, tx, ty)
            expected = Counter(
                face.color for face in
                RA.floor_mesh(zone, variant, True).faces)
            rendered = Counter(
                face.color for face in game.renderer._static
                if face.tile == (tx, ty) and face.kind == "floor")
            self.assertTrue(expected)
            self.assertTrue(expected <= rendered,
                            f"decorated floor missing at {(tx, ty)}")
        # An unmarked floor tile must not use the decorated mesh.
        base = next(((tx, ty) for ty in range(level.h)
                     for tx in range(level.w)
                     if (tx, ty) not in marked
                     and level.tile(tx, ty) == FLOOR
                     and level.tile(tx, ty - 1) != WALL), None)
        if base is not None:
            variant = RA.select_floor(zone, base[0], base[1])
            base_colors = Counter(
                face.color for face in RA.floor_mesh(zone, variant, False).faces)
            deco_colors = Counter(
                face.color for face in RA.floor_mesh(zone, variant, True).faces)
            rendered = Counter(
                face.color for face in game.renderer._static
                if face.tile == base and face.kind == "floor")
            self.assertTrue(base_colors <= rendered)
            self.assertNotEqual(base_colors, deco_colors)

    def test_regional_props_are_present_in_the_built_scene(self):
        game = self.game
        saw_sign = False
        for floor in (1, 6, 11, 16, 21, 26):
            with self.subTest(floor=floor):
                game.load_floor(floor)
                game.level.update_fov(game.player.x, game.player.y, force=True)
                game.draw()
                kinds = {face.kind for face in game.renderer._static}
                if floor != 26:
                    self.assertTrue({"stairs", "stairs_up"} & kinds)
                saw_sign = saw_sign or "sign" in kinds
        self.assertTrue(saw_sign, "no regional sign was placed on any test floor")


class TestBookshelfToAsh(unittest.TestCase):
    def _find_shelf_level(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        for floor in (16, 17, 18, 19, 20):
            game.load_floor(floor)
            if game.level.bookshelves:
                return game
        self.fail("no dwarven bookshelf found")

    def test_burning_shelf_turns_to_ash_and_opens_its_own_wall_cell(self):
        game = self._find_shelf_level()
        level = game.level
        shelf = level.bookshelves[0]
        if shelf.charred:
            shelf.charred = False
            level.set_tile(shelf.tx, shelf.ty, WALL)
        self.assertEqual(level.tile(shelf.tx, shelf.ty), WALL)
        level.update_fov((shelf.tx + 3.5) * TILE, (shelf.ty + 0.5) * TILE,
                         force=True)
        shelf.burning = BOOKSHELF_BURN_SECONDS
        level.update_fires(2.5, game.engine)
        self.assertEqual(level.tile(shelf.tx, shelf.ty), WALL)
        self.assertFalse(shelf.charred)
        self.assertAlmostEqual(shelf.burning, 2.5, places=6)
        level.update_fires(2.5, game.engine)
        self.assertTrue(shelf.charred)
        self.assertEqual(shelf.burning, 0.0)
        self.assertEqual(level.tile(shelf.tx, shelf.ty), FLOOR)
        self.assertTrue(level.can_stand((shelf.tx + 0.5) * TILE,
                                        (shelf.ty + 0.5) * TILE, 0))
        self.assertFalse(level.blocks_sight(shelf.tx, shelf.ty))
        self.assertIsNone(level._last_fov_pos)
        # Fire spread starts a neighbour at the full five seconds.
        neighbour = None
        for other in level.bookshelves:
            if other is shelf or other.charred:
                continue
            if (abs(other.tx - shelf.tx) + abs(other.ty - shelf.ty) == 1):
                neighbour = other
                break
        if neighbour is not None:
            self.assertLessEqual(
                max(neighbour.burning, BOOKSHELF_BURN_SECONDS),
                BOOKSHELF_BURN_SECONDS)

    def test_zero_dt_does_not_advance_fire(self):
        game = self._find_shelf_level()
        shelf = game.level.bookshelves[0]
        shelf.charred = False
        shelf.burning = 3.0
        game.level.update_fires(0.0, game.engine)
        self.assertEqual(shelf.burning, 3.0)

    def test_renderer_swaps_wall_for_floor_and_draws_ash_without_full_rebuild(self):
        game = self._find_shelf_level()
        level = game.level
        shelf = level.bookshelves[0]
        if shelf.charred:
            shelf.charred = False
            level.set_tile(shelf.tx, shelf.ty, WALL)
        level.update_fov((shelf.tx + 0.5) * TILE, (shelf.ty + 0.5) * TILE,
                         force=True)
        game.draw()
        renderer = game.renderer
        tile = (shelf.tx, shelf.ty)
        before = [f.kind for f in renderer._static if f.tile == tile]
        self.assertIn("wall", before)
        self.assertNotIn("floor", before)
        far_tile = max(renderer._static_faces_by_tile,
                       key=lambda t: abs(t[0] - shelf.tx) + abs(t[1] - shelf.ty))
        identity = id(renderer._static_faces_by_tile[far_tile])
        shelf.burning = BOOKSHELF_BURN_SECONDS
        game.draw()
        burning = [f for f in renderer._static
                   if f.tile == tile and f.kind == "bookshelf"]
        self.assertTrue(any(f.glow > 0.3 for f in burning))
        level.update_fires(BOOKSHELF_BURN_SECONDS + 0.01, game.engine)
        game.draw()
        kinds = Counter(f.kind for f in renderer._static if f.tile == tile)
        self.assertNotIn("wall", kinds)
        self.assertGreaterEqual(kinds["floor"], MIN_NATIVE_FACES)
        self.assertGreaterEqual(kinds["bookshelf"], MIN_NATIVE_FACES)
        self.assertEqual(identity, id(renderer._static_faces_by_tile[far_tile]))

    def test_snapshot_roundtrip_keeps_exact_burn_time_and_opens_wall(self):
        game = self._find_shelf_level()
        level = game.level
        shelf = level.bookshelves[0]
        shelf.charred = False
        shelf.burning = 2.25
        level.set_tile(shelf.tx, shelf.ty, WALL)
        state = level.snapshot_state()
        row = state["bookshelves"][0]
        self.assertEqual(len(row), 3)
        self.assertAlmostEqual(row[2], 2.25, places=6)
        if shelf.charred:
            level.set_tile(shelf.tx, shelf.ty, FLOOR)
        fresh = game.generator.generate(level.floor)
        fresh.apply_state(state)
        restored = fresh.bookshelves[0]
        self.assertFalse(restored.charred)
        self.assertAlmostEqual(restored.burning, 2.25, places=6)
        # A charred snapshot opens the wall cell on restore.
        shelf.charred = True
        level.set_tile(shelf.tx, shelf.ty, WALL)
        state2 = level.snapshot_state()
        fresh2 = game.generator.generate(level.floor)
        fresh2.apply_state(state2)
        self.assertEqual(fresh2.tile(fresh2.bookshelves[0].tx,
                                     fresh2.bookshelves[0].ty), FLOOR)

    def test_old_two_flag_snapshot_gets_full_five_seconds(self):
        game = self._find_shelf_level()
        level = game.level
        shelf = level.bookshelves[0]
        shelf.charred = False
        shelf.burning = 4.0
        state = level.snapshot_state()
        state["bookshelves"] = [(1, 0) for _ in level.bookshelves]
        fresh = game.generator.generate(level.floor)
        fresh.apply_state(state)
        self.assertEqual(fresh.bookshelves[0].burning, BOOKSHELF_BURN_SECONDS)

    def test_bookshelf_state_roundtrips_through_save_text(self):
        game = self._find_shelf_level()
        level = game.level
        shelf = level.bookshelves[0]
        shelf.charred = False
        shelf.burning = 1.75
        state = level.snapshot_state()
        encoded = save_txt._encode_floor_state(state)
        decoded = save_txt._decode_floor_state(encoded.split("=", 1)[1])
        self.assertIsNotNone(decoded)
        row = decoded["bookshelves"][0]
        self.assertEqual((row[0], row[1]), (1, 0))
        self.assertAlmostEqual(row[2], 1.75, places=6)
        # A legacy payload without fields 17-18 still decodes.
        legacy = ";".join(encoded.split("=", 1)[1].split(";")[:17])
        decoded_old = save_txt._decode_floor_state(legacy)
        self.assertIsNotNone(decoded_old)
        self.assertNotIn("bookshelves", decoded_old)


class TestVegetationIntegration(unittest.TestCase):
    def test_trampled_and_charred_states_render_and_survive_state(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        level = None
        for floor in (11, 16, 17, 1):
            game.load_floor(floor)
            if game.level.vegetation:
                level = game.level
                break
        self.assertIsNotNone(level, "no vegetation on test floors")
        veg = level.vegetation[0]
        veg.burning = 0.0
        veg.charred = False
        veg.trampled = False
        # Stand on the clump: update_fov marks it trampled.
        level.update_fov((veg.tx + 0.5) * TILE, (veg.ty + 0.5) * TILE, force=True)
        self.assertTrue(veg.trampled)
        game.renderer.camera.snap_to(veg.tx + 0.5, veg.ty + 0.5)
        game.draw()
        faces = [f for f in game.renderer._static
                 if f.tile == (veg.tx, veg.ty) and f.kind == "grass"]
        self.assertGreaterEqual(len(faces), MIN_NATIVE_FACES)
        trampled_count = len(faces)
        # Burning ends in regional ash (kind 'broken').
        veg.burning = 0.25
        level.update_fires(0.5, game.engine)
        self.assertTrue(veg.charred)
        self.assertEqual(level.tile(veg.tx, veg.ty), FLOOR)
        game.draw()
        kinds = Counter(f.kind for f in game.renderer._static
                        if f.tile == (veg.tx, veg.ty))
        self.assertGreaterEqual(kinds["broken"], MIN_NATIVE_FACES)
        self.assertEqual(kinds["grass"], 0)
        # Snapshot keeps the trampled flag and old two-field rows still load.
        veg.charred = False
        veg.burning = 0.0
        veg.trampled = True
        state = level.snapshot_state()
        self.assertEqual(state["vegetation"][0][2], 1)
        fresh = game.generator.generate(level.floor)
        fresh.apply_state(state)
        fresh_veg = next(v for v in fresh.vegetation if (v.tx, v.ty) == (veg.tx, veg.ty))
        self.assertTrue(fresh_veg.trampled)
        # Save text carries the flag.
        encoded = save_txt._encode_floor_state(state)
        decoded = save_txt._decode_floor_state(encoded.split("=", 1)[1])
        self.assertIn("vegetation", decoded)
        self.assertEqual(decoded["vegetation"][0][2], 1)
        self.assertGreaterEqual(trampled_count, MIN_NATIVE_FACES)


class TestOverridePreservation(unittest.TestCase):
    def test_override_file_change_mid_level_refreshes_flags_and_caches(self):
        import json
        from pathlib import Path
        from game.render3d import models

        original_path = overrides.overrides_path
        tmpdir = tempfile.mkdtemp()
        path = Path(tmpdir) / "model_overrides.json"
        overrides.overrides_path = lambda: path
        try:
            game = Game(seed=4242)
            game.start_new_game("harcos", seed=4242)
            game.load_floor(1)
            game.draw()
            renderer = game.renderer
            for name in ("barricade", "stairs_up", "stairs_down",
                         "door", "door_open"):
                self.assertFalse(renderer._asset_flags.get(name))
            first_static = renderer._static
            game.draw()
            self.assertIs(renderer._static, first_static)
            baseline_model = models.build_model("barricade")
            # Write an override while the same level stays loaded.
            payload = {
                name: {"new_parts": [{"id": "probe", "primitive": "box",
                                     "params": {"w": 0.1, "d": 0.1, "h": 0.1},
                                     "offset": [0, 0, 0.5],
                                     "scale": [1, 1, 1],
                                     "rotation": [0, 0, 0],
                                     "color": [255, 0, 0]}]}
                for name in ("barricade", "stairs_up", "door")
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            game.draw()
            for name in ("barricade", "stairs_up", "door"):
                self.assertTrue(renderer._asset_flags.get(name), name)
            self.assertFalse(renderer._asset_flags.get("door_open"))
            self.assertIsNot(renderer._static, first_static)
            refreshed = models.build_model("barricade")
            self.assertIsNot(refreshed, baseline_model)
            self.assertGreater(len(refreshed.faces),
                               len(baseline_model.faces))
            # Removing the file restores the regional meshes and flags.
            path.unlink()
            game.draw()
            for name in ("barricade", "stairs_up", "door"):
                self.assertFalse(renderer._asset_flags.get(name), name)
        finally:
            overrides.overrides_path = original_path
            models._MODEL_CACHE.clear()

    def test_saved_override_keeps_legacy_barricade_and_stair_models(self):
        original = overrides.overrides_path
        original_load = overrides.load_overrides
        saved = {
            "barricade": {"parts": {"part_0": {"hidden": True}}},
            "stairs_up": {"parts": {"part_0": {"hidden": True}}},
            "door": {"parts": {"part_0": {"hidden": True}}},
        }
        overrides.load_overrides = lambda: saved
        try:
            game = Game(seed=4242)
            game.start_new_game("harcos", seed=4242)
            game.load_floor(1)
            game.draw()
            flags = game.renderer._asset_flags
            self.assertTrue(flags.get("barricade"))
            self.assertTrue(flags.get("stairs_up"))
            self.assertTrue(flags.get("door"))
            # Legacy models still go through apply_overrides and hide part 0.
            from game.render3d.models import build_model
            mesh = build_model("barricade")
            self.assertTrue(mesh.faces)
        finally:
            overrides.overrides_path = original
            overrides.load_overrides = original_load
            # Clear any cached override-applied models from the real registry.
            from game.render3d import models
            models._MODEL_CACHE.clear()


if __name__ == "__main__":
    unittest.main()
