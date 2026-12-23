"""3D Stack staging -> normalization -> runtime registry integration tests."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

pygame.init()

from game.bosses.goo import Goo  # noqa: E402
from game.config import LOGICAL_H, LOGICAL_W  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import asset_registry, models  # noqa: E402
from game.render3d.geometry import Mesh  # noqa: E402
from game.render3d.models import build_model, has_model  # noqa: E402
from game.render3d.preview import draw_item_preview  # noqa: E402


def _load_tool(name: str):
    path = ROOT / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_tool_{name}", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_tool("generate_3dstack_staging")
IMPORTER = _load_tool("import_3dstack")

RAW = ROOT / "assets_raw" / "3dstack"
RUNTIME = ROOT / "assets" / "models"
TRIALS = {
    "weapon/iron_oathblade": ("weapon", "iron_oathblade", 300, 0.78),
    "helm/antler_guard_helm": ("helm", "antler_guard_helm", 420, 0.52),
    "creature/bog_ooze": ("creature", "bog_ooze", 360, 0.62),
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestStagingManifests(unittest.TestCase):
    def test_three_categories_share_one_style_preset(self):
        profiles = json.loads((RAW / "style_profiles.json").read_text(encoding="utf-8"))
        for rel, (category, asset_id, max_faces, target_height) in TRIALS.items():
            with self.subTest(asset=rel):
                folder = RAW / rel
                manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                for key in ("seed", "prompt", "negative_prompt", "preset",
                            "stack_commit", "timestamp", "category", "asset_id",
                            "target_sprite", "generator", "provider", "files",
                            "sha256", "texture", "license"):
                    self.assertIn(key, manifest, key)
                self.assertEqual(manifest["preset"], profiles["style_id"])
                self.assertEqual(manifest["stack_commit"], profiles["stack_commit"])
                self.assertEqual(manifest["category"], category)
                self.assertEqual(manifest["asset_id"], asset_id)
                self.assertEqual(manifest["max_faces"], max_faces)
                self.assertAlmostEqual(manifest["target_height"], target_height)
                self.assertIn("local-procedural", manifest["generator"])
                # Honest provenance: the fallback is never presented as TRELLIS.2.
                self.assertIn("NOT TRELLIS.2", manifest["notes"])
                self.assertNotIn("trellis", manifest["generator"].lower())
                for rel_name in ("brief.json", "model.glb", "albedo.png"):
                    self.assertTrue((folder / rel_name).is_file(), rel_name)
                    self.assertEqual(manifest["sha256"][
                        {"brief.json": "brief", "model.glb": "model",
                         "albedo.png": "texture"}[rel_name]],
                        _sha(folder / rel_name))
                self.assertEqual((folder / "model.glb").read_bytes()[:4], b"glTF")
        ids = {json.loads((RAW / rel / "manifest.json").read_text(
            encoding="utf-8"))["asset_id"] for rel in TRIALS}
        self.assertEqual(ids, {"iron_oathblade", "antler_guard_helm", "bog_ooze"})

    def test_generator_refuses_silent_overwrite(self):
        manifest = RAW / "weapon" / "iron_oathblade" / "manifest.json"
        before = manifest.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            code = GENERATOR.main([])
        self.assertEqual(code, 2)
        self.assertEqual(manifest.read_bytes(), before)


class TestImporterNormalization(unittest.TestCase):
    def test_runtime_assets_are_valid_and_grounded(self):
        index = json.loads((RUNTIME / "index.json").read_text(encoding="utf-8"))
        for rel, (_category, asset_id, max_faces, target_height) in TRIALS.items():
            with self.subTest(asset=asset_id):
                self.assertIn(asset_id, index["assets"])
                path = RUNTIME / index["assets"][asset_id]["file"]
                result = IMPORTER.validate_runtime(path)
                self.assertTrue(result["ok"])
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["normalization"]["yaw_deg"], 0.0)
                zs = [v[2] for v in data["vertices"]]
                self.assertAlmostEqual(min(zs), 0.0, places=5)
                self.assertAlmostEqual(max(zs), target_height, places=3)
                self.assertLessEqual(len(data["faces"]), max_faces)
                self.assertEqual(data["metrics"]["source_faces"] > 0, True)
                texture = RUNTIME / data["texture"]["file"]
                self.assertTrue(texture.is_file())
                self.assertLessEqual(max(data["texture"]["width"],
                                         data["texture"]["height"]), 512)

    def test_no_silent_overwrite_and_identical_rerun(self):
        manifest = RAW / "helm" / "antler_guard_helm" / "manifest.json"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = IMPORTER.normalize_asset(manifest, root)
            self.assertFalse(first["up_to_date"])
            runtime_json = root / "helm" / "antler_guard_helm.json"
            original = runtime_json.read_bytes()
            second = IMPORTER.normalize_asset(manifest, root)
            self.assertTrue(second["up_to_date"])
            self.assertEqual(second["changed"], [])
            self.assertEqual(runtime_json.read_bytes(), original)
            # Different content must never be replaced without --force.
            runtime_json.write_bytes(b'{"tampered":true}\n')
            with self.assertRaises(FileExistsError):
                IMPORTER.normalize_asset(manifest, root)
            self.assertEqual(runtime_json.read_bytes(), b'{"tampered":true}\n')
            # --force restores the deterministic output.
            forced = IMPORTER.normalize_asset(manifest, root, force=True)
            self.assertIn("helm/antler_guard_helm.json", forced["changed"])
            self.assertEqual(runtime_json.read_bytes(), original)

    def test_polygon_gate_reduces_and_rescales(self):
        triangles = []
        color = (120, 110, 100)
        for ix in range(20):
            for iy in range(20):
                x0, x1 = ix * 0.05, (ix + 1) * 0.05
                y0, y1 = iy * 0.05, (iy + 1) * 0.05
                triangles.append(((x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), color))
                triangles.append(((x0, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0), color))
        self.assertEqual(len(triangles), 800)
        verts, faces, warnings = IMPORTER._normalize_triangles(triangles, 0.5, 40)
        self.assertGreater(len(faces), 0)
        self.assertLessEqual(len(faces), 40)
        self.assertAlmostEqual(min(v[2] for v in verts), 0.0, places=5)
        self.assertAlmostEqual(max(v[2] for v in verts), 0.5, places=3)
        self.assertTrue(any("polygon gate" in w for w in warnings), warnings)

    def test_texture_gate_downscales_oversized_texture(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_dir = root / "staging"
            src_dir.mkdir()
            Image.new("RGB", (1024, 512), (90, 70, 50)).save(src_dir / "big.png")
            manifest = {"texture": {"file": "big.png"}}
            texture = IMPORTER._process_texture(
                manifest, src_dir, root / "runtime", "weapon", "big_tex", 512)
            self.assertTrue(texture["downscaled"])
            self.assertEqual((texture["width"], texture["height"]), (512, 256))
            self.assertTrue(any("texture gate" in w for w in texture["warnings"]))

    def test_obj_loader_and_fbx_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            obj = Path(tmp) / "tri.obj"
            obj.write_text(
                "v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\n"
                "f 1 2 3\nf 1 3 4\n", encoding="utf-8")
            triangles = IMPORTER.load_source(obj)
            self.assertEqual(len(triangles), 2)
            fbx = Path(tmp) / "bad.fbx"
            fbx.write_bytes(b"fbx")
            with self.assertRaises(ValueError):
                IMPORTER.load_source(fbx)


class TestRuntimeRegistry(unittest.TestCase):
    def setUp(self):
        asset_registry.clear_cache()
        models._MODEL_CACHE.clear()

    def tearDown(self):
        asset_registry.clear_cache()
        models._MODEL_CACHE.clear()

    def test_bindings_and_aliases_resolve_imported_meshes(self):
        bindings = asset_registry.load_bindings()
        # Goo keeps its detailed procedural legacy parts; the bog_ooze asset
        # is exposed through its own creature alias.
        self.assertNotIn("goo", bindings)
        self.assertEqual(bindings["item_3dstack_oathblade"], "iron_oathblade")
        self.assertEqual(bindings["item_3dstack_antler_helm"], "antler_guard_helm")
        self.assertEqual(bindings["item_antler_guard_helm"], "antler_guard_helm")
        self.assertEqual(bindings["creature_3dstack_bog_ooze"], "bog_ooze")
        for sprite, asset_id in (
                ("item_3dstack_oathblade", "iron_oathblade"),
                ("item_3dstack_antler_helm", "antler_guard_helm"),
                ("creature_3dstack_bog_ooze", "bog_ooze")):
            with self.subTest(sprite=sprite):
                mesh = build_model(sprite)
                self.assertIsInstance(mesh, Mesh)
                self.assertTrue(has_model(sprite))
                imported = asset_registry.asset_mesh_by_id(asset_id)
                self.assertIsNotNone(imported)
                self.assertEqual(len(mesh.faces), len(imported.faces))
                self.assertEqual(len(mesh.vertices), len(imported.vertices))
                self.assertAlmostEqual(min(v[2] for v in mesh.vertices), 0.0, places=5)

    def test_bog_ooze_asset_is_grounded_and_keeps_goo_water_clearance(self):
        mesh = build_model("creature_3dstack_bog_ooze", (26, 25, 30))
        imported = asset_registry.asset_mesh_by_id("bog_ooze")
        self.assertEqual(len(mesh.faces), len(imported.faces))
        self.assertGreater(len(mesh.faces), 12)
        self.assertAlmostEqual(min(v[2] for v in mesh.vertices), 0.0, places=5)
        for face in mesh.faces:
            red, green, blue = face.color
            self.assertFalse(green > red + 20 and green > blue + 20, face.color)
        goo = Goo(100, 100)
        level = DungeonGenerator(4242).generate(5)
        goo.x, goo.y = level.boss.x, level.boss.y
        self.assertTrue(level.is_water(goo.x, goo.y))
        anchor = goo.ground_anchor_z(level) + goo.body_sink
        self.assertGreater(anchor, 0.0)
        # Runtime mesh bottom is z=0, so the rendered minimum is the anchor:
        # the imported ooze cannot dip into the water blocks.
        self.assertAlmostEqual(min(v[2] for v in mesh.vertices) + anchor,
                               anchor, places=6)
        # The real Goo boss keeps its detailed legacy geometry and parts.
        self.assertEqual(len(models.build_model("goo").parts) > 0, True)

    def test_missing_or_corrupt_asset_falls_back_to_existing_builder(self):
        models._MODEL_CACHE.pop(("item_3dstack_oathblade", (180, 160, 130), None), None)
        with patch.object(asset_registry, "_load_asset", return_value=None):
            asset_registry.clear_cache()
            self.assertFalse(has_model("item_3dstack_oathblade"))
            fallback = build_model("item_3dstack_oathblade")
            self.assertIsInstance(fallback, Mesh)
            self.assertGreater(len(fallback.faces), 0)
            self.assertFalse(has_model("creature_3dstack_bog_ooze"))
        asset_registry.clear_cache()
        models._MODEL_CACHE.clear()
        self.assertTrue(has_model("item_3dstack_oathblade"))
        restored = build_model("item_3dstack_oathblade")
        self.assertEqual(len(restored.faces), 166)

    def test_registry_validation_rejects_bad_yaw_and_sunk_pivot(self):
        base = {
            "format": "sbd-mesh-v1", "asset_id": "x",
            "normalization": {"yaw_deg": 0.0},
            "vertices": [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
            "faces": [{"indices": [0, 1, 2], "color": [1, 2, 3]}],
        }
        asset_registry._validate_and_build(base, "x")
        bad_yaw = json.loads(json.dumps(base))
        bad_yaw["normalization"]["yaw_deg"] = 15.0
        with self.assertRaises(ValueError):
            asset_registry._validate_and_build(bad_yaw, "x")
        sunk = json.loads(json.dumps(base))
        sunk["vertices"][0][2] = -0.1
        with self.assertRaises(ValueError):
            asset_registry._validate_and_build(sunk, "x")

    def test_frozen_bundle_models_dir_is_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            models_dir = Path(tmp) / "assets" / "models"
            models_dir.mkdir(parents=True)
            (models_dir / "index.json").write_text('{"format":"sbd-mesh-v1","assets":{}}',
                                                   encoding="utf-8")
            with patch.object(sys, "_MEIPASS", tmp, create=True):
                self.assertEqual(asset_registry.models_dir(), models_dir)

    def test_antler_guard_helm_item_equips_in_seven_slot_inventory(self):
        game = Game(seed=21)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=21)
        player = game.player
        key = "antler_guard_helm"
        player.add_item(key, 1)
        game.show_inventory = True
        game.draw()
        hud = game.hud
        self.assertEqual(len(hud.inventory_equip_slots), 7)
        row_rect = next(rect for rect, _kind, row_key, _name
                        in hud.inventory_rows if row_key == key)
        slot_rect = next(rect for rect, slot in hud.inventory_equip_slots
                         if slot == "helm")
        game._inventory_pointer_down(row_rect.center, 1)
        game._inventory_pointer_move((row_rect.centerx + 14, row_rect.centery))
        surface = pygame.Surface((LOGICAL_W, LOGICAL_H))
        hud.draw(surface, game, (0, 0))
        self.assertIn("helm", hud.inventory_legal_slots)
        game._inventory_pointer_up(slot_rect.center, 1)
        self.assertEqual(player.helm_key, key)
        # Live model + yaw: redrawing keeps the current spin and the worn helm.
        hud.inventory_yaw = 0.7
        game.draw()
        self.assertAlmostEqual(hud.inventory_yaw, 0.7)
        self.assertEqual(player.helm_key, key)
        geared = models.build_player_geared(
            player.sprite, player.color, player.accent_color,
            player.armor_key, player.active_shield_key, key)
        bare = models.build_player_geared(
            player.sprite, player.color, player.accent_color,
            player.armor_key, player.active_shield_key, None)
        self.assertGreater(len(geared.faces), len(bare.faces))
        self.assertIsNotNone(models._helm_builder(key))

    def test_imported_aliases_render_in_inventory_preview(self):
        surface = pygame.Surface((160, 160))
        for sprite in ("item_3dstack_oathblade", "item_3dstack_antler_helm"):
            with self.subTest(sprite=sprite):
                surface.fill((0, 0, 0))
                draw_item_preview(surface, pygame.Rect(8, 8, 144, 144), sprite,
                                  (200, 190, 170), angle=0.4, relative=True)
                colours = {tuple(surface.get_at((x, y))[:3])
                           for x in range(0, 160, 4) for y in range(0, 160, 4)}
                self.assertGreater(len(colours), 3)
                self.assertTrue(any(c != (0, 0, 0) for c in colours))


if __name__ == "__main__":
    unittest.main()
