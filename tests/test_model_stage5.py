"""Regression checks for editable equipment and floor-mechanism models."""
import unittest
from unittest.mock import patch

from game.render3d.models import build_model
from game.render3d.trap_models import _frame_mesh, EMBLEM_Z
from game.render3d.overrides import apply_overrides


def bounds(part):
    return tuple((min(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices),
                  max(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


class EditableModelsTest(unittest.TestCase):
    def test_armor_keeps_existing_editor_ids(self):
        expected = {'item_robes': 5, 'item_leather': 5, 'item_chain': 10,
                    'item_scale': 22, 'item_studded': 11}
        for key, count in expected.items():
            with self.subTest(key=key):
                mesh = build_model(key, (180, 160, 130))
                self.assertEqual([p.id for p in mesh.parts],
                                 [f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.face_parts), len(mesh.faces))
                with patch('game.render3d.overrides.load_overrides',
                           return_value={key: {'parts': {'part_0': {'hidden': True}}}}):
                    self.assertLess(len(apply_overrides(key, mesh).faces), len(mesh.faces))

    def test_scale_plates_overlap_body_depth(self):
        mesh = build_model('item_scale', (180, 160, 130))
        body = bounds(mesh.parts[0])
        for part in mesh.parts[10:]:
            plate = bounds(part)
            self.assertGreater(plate[1][1], body[1][0])
            self.assertLess(plate[1][0], body[1][0])

    def test_trap_frame_bed_and_rivets_are_connected(self):
        frame = _frame_mesh((70, 60, 50))
        slab, bed = bounds(frame.parts[0]), bounds(frame.parts[1])
        self.assertLess(bed[2][0], slab[2][1])
        self.assertAlmostEqual(bed[2][1], EMBLEM_Z)
        rail_top = bounds(frame.parts[2])[2][1]
        for rivet in frame.parts[6:10]:
            self.assertLess(bounds(rivet)[2][0], rail_top)
        self.assertAlmostEqual(bounds(frame.parts[10])[2][0], EMBLEM_Z, delta=0.0002)

    def test_locked_chest_existing_ids_and_backpack_straps(self):
        chest = build_model('chest_locked')
        self.assertEqual([p.id for p in chest.parts[:10]], [f'part_{i}' for i in range(10)])
        bag = build_model('green_backpack')
        body = bounds(bag.parts[0])
        for strap in bag.parts[5:7]:
            b = bounds(strap)
            for axis in range(3):
                self.assertLess(b[axis][0], body[axis][1])
                self.assertGreater(b[axis][1], body[axis][0])


if __name__ == '__main__':
    unittest.main()
