"""Regression tests for the override layer.

Confirmed defects covered here:
* ``apply_overrides`` used ``Mesh.add(_record=False)`` and then appended part
  ids again, so a 10-face mesh produced 20 ``face_parts`` entries (starting
  with empty ids) and an empty ``parts`` list.
* Hiding every part fell back to the original full mesh.

These tests inject overrides with a mocked ``load_overrides``; they never read
or write a real ``model_overrides.json`` file.
"""
import unittest
from unittest.mock import patch

from game.render3d.geometry import Mesh, box
from game.render3d.overrides import apply_overrides


def two_part_mesh():
    mesh = Mesh()
    mesh.add(box(0.2, 0.2, 0.2, (180, 160, 130)))
    mesh.add(box(0.1, 0.1, 0.3, (120, 100, 90)))
    return mesh


class ApplyOverridesGeometryTest(unittest.TestCase):
    def test_face_parts_match_faces_and_parts_not_empty(self):
        mesh = two_part_mesh()
        self.assertEqual(len(mesh.faces), 10)
        mocked = {"test": {"parts": {"part_0": {"color": [10, 20, 30]}}}}
        with patch("game.render3d.overrides.load_overrides", return_value=mocked):
            out = apply_overrides("test", mesh)

        self.assertEqual(len(out.faces), 10)
        self.assertEqual(len(out.face_parts), len(out.faces))
        self.assertEqual(len(out.vertices), len(mesh.vertices))
        self.assertEqual([p.id for p in out.parts], ["part_0", "part_1"])
        valid = {p.id for p in out.parts}
        self.assertTrue(all(pid in valid for pid in out.face_parts))
        # Every part keeps its original face count in face_parts.
        self.assertEqual(out.face_parts.count("part_0"), 5)
        self.assertEqual(out.face_parts.count("part_1"), 5)
        # The color override reached the faces.
        self.assertTrue(all(f.color == (10, 20, 30)
                            for f in out.faces[:5]))

    def test_hidden_part_is_removed_with_consistent_metadata(self):
        mesh = two_part_mesh()
        mocked = {"test": {"parts": {"part_0": {"hidden": True}}}}
        with patch("game.render3d.overrides.load_overrides", return_value=mocked):
            out = apply_overrides("test", mesh)

        self.assertEqual(len(out.faces), 5)
        self.assertEqual(len(out.face_parts), len(out.faces))
        self.assertEqual([p.id for p in out.parts], ["part_1"])
        self.assertTrue(all(pid == "part_1" for pid in out.face_parts))

    def test_all_hidden_returns_empty_mesh_not_fallback(self):
        mesh = two_part_mesh()
        mocked = {"test": {"parts": {"part_0": {"hidden": True},
                                    "part_1": {"hidden": True}}}}
        with patch("game.render3d.overrides.load_overrides", return_value=mocked):
            out = apply_overrides("test", mesh)

        self.assertEqual(out.faces, [])
        self.assertEqual(out.vertices, [])
        self.assertEqual(out.face_parts, [])
        self.assertNotEqual(out.faces, mesh.faces)

    def test_new_part_gets_id_per_face(self):
        mesh = two_part_mesh()
        mocked = {"test": {"new_parts": [
            {"id": "extra", "primitive": "box",
             "params": {"w": 0.1, "d": 0.1, "h": 0.1},
             "offset": [0.0, 0.0, 0.5]},
        ]}}
        with patch("game.render3d.overrides.load_overrides", return_value=mocked):
            out = apply_overrides("test", mesh)

        self.assertEqual(len(out.face_parts), len(out.faces))
        self.assertEqual(len(out.faces), 15)
        self.assertEqual([p.id for p in out.parts], ["part_0", "part_1", "extra"])
        self.assertEqual(out.face_parts.count("extra"), 5)
        self.assertIn("extra", {p.id for p in out.parts})

    def test_no_entry_returns_same_mesh(self):
        mesh = two_part_mesh()
        with patch("game.render3d.overrides.load_overrides", return_value={}):
            out = apply_overrides("test", mesh)
        self.assertIs(out, mesh)


if __name__ == "__main__":
    unittest.main()
