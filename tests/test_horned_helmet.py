"""Tests for the BG1-inspired Horned Helmet and its helmet slot."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.core.player import Player  # noqa: E402
from game.core.save_txt import load_game_file, save_game  # noqa: E402
from game.data.classes import HERO_CLASSES  # noqa: E402
from game.data.items import (  # noqa: E402
    ARMORS, is_helm, item_visual, split_upgrade, upgraded_key,
)
from game.game import Game  # noqa: E402
from game.render3d.horned_helmet_model import build_horned_helmet  # noqa: E402
from game.render3d.models import (  # noqa: E402
    build_model, build_player_geared, build_player_parts, model_for_entity,
)
from game.render3d.overrides import apply_overrides  # noqa: E402

HELM = "horned_helmet"


def _mirror_ok(vertices) -> bool:
    points = {(round(x, 6), round(y, 6), round(z, 6)) for x, y, z in vertices}
    return all((round(-x, 6), round(y, 6), round(z, 6)) in points
               for x, y, z in vertices)


class TestHornedHelmetItem(unittest.TestCase):
    def test_item_is_a_separate_helmet_slot(self):
        self.assertIn(HELM, ARMORS)
        entry = ARMORS[HELM]
        self.assertEqual(entry.slot, "helm")
        self.assertEqual(entry.name, "Szarvas sisak")
        self.assertTrue(is_helm(HELM))
        self.assertTrue(is_helm(upgraded_key(HELM, 2)))
        self.assertFalse(is_helm("chain"))
        self.assertEqual(item_visual(HELM), "item_horned_helmet")

    def test_warrior_starts_without_helmet_or_shield_and_keeps_cloth_armour(self):
        warrior = Player(0, 0, "harcos")
        self.assertIsNone(warrior.helm_key)
        self.assertIsNone(warrior.shield_key)
        self.assertEqual(warrior.armor_key, "cloth")
        self.assertEqual(warrior.item_count(HELM), 0)
        self.assertEqual(warrior.item_count("buckler"), 0)
        self.assertEqual(warrior.ac_parts()["helm"], 0)
        for key, cls in HERO_CLASSES.items():
            self.assertIsNone(cls.helm, key)
            if key == "harcos":
                self.assertIsNone(cls.shield, key)
        # The deer helmet is still ordinary loot the hero can wear.
        warrior.add_item(HELM, 1)
        self.assertEqual(warrior.equip(HELM), HELM)
        self.assertEqual(warrior.helm_key, HELM)
        self.assertEqual(warrior.ac_parts()["helm"], -1)

    def test_other_classes_can_equip_it_without_losing_body_armour(self):
        mage = Player(0, 0, "varazslo")
        mage.add_item(HELM)
        before_armor = mage.armor_key
        self.assertEqual(mage.equip(HELM), HELM)
        self.assertEqual(mage.helm_key, HELM)
        self.assertEqual(mage.armor_key, before_armor)
        self.assertEqual(mage.ac_parts()["helm"], -1)

    def test_upgraded_helmet_scales_and_stays_equipped(self):
        warrior = Player(0, 0, "harcos")
        key = upgraded_key(HELM, 2)
        warrior.add_item(key)
        self.assertEqual(warrior.equip(key), key)
        self.assertEqual(warrior.helm_key, key)
        self.assertEqual(warrior.helm_upgrade(), 2)
        self.assertEqual(warrior.helm_ac_mod(), -3)
        self.assertEqual(warrior.ac_parts()["helm"], -3)

    def test_helmet_is_saved_and_loaded(self):
        game = Game(seed=77)
        game.start_new_game("varazslo", seed=77)
        game.player.add_item(HELM)
        game.player.equip(HELM)
        tmp = Path(tempfile.mkdtemp(prefix="doteye-helm-"))
        try:
            path = save_game(game, slot=1, directory=tmp)
            other = Game(seed=1)
            other.start_new_game("varazslo", seed=1)
            load_game_file(other, path)
            self.assertEqual(other.player.helm_key, HELM)
            self.assertEqual(other.player.armor_key, game.player.armor_key)
        finally:
            for item in tmp.glob("*"):
                item.unlink(missing_ok=True)
            tmp.rmdir()


class TestHornedHelmetGeometry(unittest.TestCase):
    def setUp(self):
        self.mesh = build_model(item_visual(HELM), ARMORS[HELM].color)

    def test_mesh_is_built_from_named_geometric_parts(self):
        ids = {part.id for part in self.mesh.parts}
        for required in ("dome", "brow_0", "brow_4", "brow_stud", "crest_0",
                         "crest_4", "nasal_upper", "nasal_lower",
                         "neck_lame_0", "neck_side_l", "cheek_l", "cheek_r",
                         "face_rim_l", "jaw_l", "horn_socket_l",
                         "horn_l_0", "horn_l_3", "horn_r_0", "horn_r_3"):
            self.assertIn(required, ids)
        self.assertNotIn("visor", ids)
        self.assertEqual(len(self.mesh.face_parts), len(self.mesh.faces))
        self.assertTrue(all(pid in ids for pid in self.mesh.face_parts))
        # At least 200 faces, still clean and readable (no micro-voxel cloud).
        self.assertGreaterEqual(len(self.mesh.faces), 200)
        self.assertLessEqual(len(self.mesh.faces), 420)

    def test_horns_are_symmetric_and_smaller_than_the_dome_rise(self):
        self.assertTrue(_mirror_ok(self.mesh.vertices))
        dome_z = [v[2] for v, pid in self._vertices_by_part("dome")]
        horn_z = [v[2] for pid, verts in self._parts()
                  if pid.startswith("horn_")
                  and not pid.startswith("horn_socket_") for v in verts]
        rise = max(horn_z) - max(dome_z)
        self.assertGreater(rise, 0.05)
        self.assertLess(rise, 0.11)
        left = sorted((round(x, 6), round(y, 6), round(z, 6))
                      for pid, verts in self._parts() if "_l_" in pid
                      for x, y, z in verts)
        right = sorted((round(-x, 6), round(y, 6), round(z, 6))
                       for pid, verts in self._parts() if "_r_" in pid
                       for x, y, z in verts)
        self.assertEqual(left, right)

    def test_face_opening_leaves_both_eyes_clear(self):
        head_space = build_horned_helmet()
        for part in head_space.parts:
            ox, oy, oz = part.offset
            geometry = part.mesh
            if geometry is None:
                continue
            for face in geometry.faces:
                cx = sum(geometry.vertices[i][0] for i in face.indices) / len(face.indices) + ox
                cy = sum(geometry.vertices[i][1] for i in face.indices) / len(face.indices) + oy
                cz = sum(geometry.vertices[i][2] for i in face.indices) / len(face.indices) + oz
                for side in (-1, 1):
                    blocked = (0.032 < side * cx < 0.080
                               and cy < -0.105
                               and 0.070 < cz < 0.120)
                    self.assertFalse(blocked, f"{part.id} covers the eye area")

    def _parts(self):
        out = []
        for part in self.mesh.parts:
            if part.mesh is None:
                out.append((part.id, []))
                continue
            ox, oy, oz = part.offset
            out.append((part.id, [(x + ox, y + oy, z + oz)
                                  for x, y, z in part.mesh.vertices]))
        return out

    def _vertices_by_part(self, wanted):
        for part in self.mesh.parts:
            if part.id == wanted and part.mesh is not None:
                for vx, vy, vz in part.mesh.vertices:
                    ox, oy, oz = part.offset
                    yield (vx + ox, vy + oy, vz + oz), part.id

    def test_ground_model_sits_above_the_floor(self):
        self.assertGreater(min(v[2] for v in self.mesh.vertices), 0.0)
        self.assertLess(max(v[2] for v in self.mesh.vertices), 0.80)

    def test_override_can_hide_one_part_with_consistent_metadata(self):
        mocked = {item_visual(HELM): {"parts": {"horn_l_0": {"hidden": True}}}}
        with patch("game.render3d.overrides.load_overrides", return_value=mocked):
            out = apply_overrides(item_visual(HELM), self.mesh)
        self.assertEqual(len(out.face_parts), len(out.faces))
        self.assertEqual(len(out.faces), len(self.mesh.faces) - 12)
        self.assertNotIn("horn_l_0", {part.id for part in out.parts})
        self.assertTrue(all(pid != "horn_l_0" for pid in out.face_parts))


class TestHornedHelmetOnWarrior(unittest.TestCase):
    def setUp(self):
        self.player = Player(0, 0, "harcos")
        self.player.add_item(HELM, 1)
        self.player.equip(HELM)

    def test_warrior_rig_carries_the_helmet_on_the_head(self):
        without = build_player_parts(self.player.sprite, self.player.color,
                                     self.player.accent_color,
                                     self.player.armor_key, "buckler")
        with_helm = build_player_parts(self.player.sprite, self.player.color,
                                       self.player.accent_color,
                                       self.player.armor_key, "buckler",
                                       self.player.helm_key)
        bare_head = without["head"][0]
        helmed_head = with_helm["head"][0]
        self.assertEqual(len(helmed_head.parts), len(bare_head.parts) + 1)
        self.assertGreater(len(helmed_head.faces), len(bare_head.faces))
        self.assertGreater(max(v[2] for v in helmed_head.vertices), 1.24)
        self.assertLess(max(v[2] for v in helmed_head.vertices), 1.30)
        self.assertGreaterEqual(min(v[2] for v in with_helm["head"][0].vertices),
                                min(v[2] for v in bare_head.vertices) - 0.02)

    def test_model_for_entity_matches_the_helmed_gear_mesh(self):
        mesh, _scale = model_for_entity(self.player)
        shield = self.player.active_shield_key
        geared = build_player_geared(self.player.sprite, self.player.color,
                                     self.player.accent_color,
                                     self.player.armor_key, shield,
                                     self.player.helm_key)
        self.assertEqual(mesh.vertices, geared.vertices)
        no_helm = build_player_geared(self.player.sprite, self.player.color,
                                      self.player.accent_color,
                                      self.player.armor_key, shield)
        self.assertGreater(len(mesh.faces), len(no_helm.faces))


if __name__ == "__main__":
    unittest.main()
