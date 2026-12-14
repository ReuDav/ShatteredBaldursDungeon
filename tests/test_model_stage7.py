"""Rat/crab, open-door and editor compatibility regressions."""
import unittest
from unittest.mock import patch

from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides
from game.render3d.rat_tail_low import COLORS, FACES, VERTICES


def bounds(part):
    return tuple((min(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices),
                  max(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


def boxes_overlap(a, b, tolerance=0.0):
    return all(a[i][0] <= b[i][1] + tolerance and b[i][0] <= a[i][1] + tolerance
               for i in range(3))


class CreatureAndSceneryTest(unittest.TestCase):
    def test_editor_part_ids_and_hide_overrides(self):
        original_counts = {'rat': 8, 'crab': 26, 'door_open': 23,
                           'door_open_double_left': 10, 'door_open_double_right': 10,
                           'pylon': 3, 'throne': 10}
        for key,count in original_counts.items():
            with self.subTest(key=key):
                mesh=build_model(key)
                self.assertEqual([p.id for p in mesh.parts[:count]],
                                 [f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.faces),len(mesh.face_parts))
                with patch('game.render3d.overrides.load_overrides',
                           return_value={key:{'parts':{'part_0':{'hidden':True}}}}):
                    self.assertLess(len(apply_overrides(key,mesh).faces),len(mesh.faces))

    def test_rat_preserves_tail_part_and_four_leg_positions(self):
        rat=build_model('rat',(120,100,80))
        self.assertEqual(len(rat.parts),12)
        self.assertEqual(len(rat.parts[6].mesh.vertices),len(VERTICES))
        self.assertEqual(len(rat.parts[6].mesh.faces),len(FACES))
        self.assertTrue(all(0 <= row[3] < len(COLORS) for row in FACES))
        feet=[rat.parts[i] for i in (3,5,8,9)]
        self.assertEqual(len({p.offset[:2] for p in feet}),4)
        for foot in feet:self.assertTrue(boxes_overlap(bounds(foot),bounds(rat.parts[0])))
        self.assertTrue(boxes_overlap(bounds(rat.parts[11]),bounds(rat.parts[1])))

    def test_crab_eight_segmented_legs_meet(self):
        crab=build_model('crab',(176,88,64))
        self.assertEqual(len(crab.parts),34)
        for i in (3,5,7,9,26,28,30,32):
            with self.subTest(upper=i):
                upper,lower=bounds(crab.parts[i]),bounds(crab.parts[i+1])
                self.assertTrue(boxes_overlap(upper,lower,tolerance=0.005))
                self.assertTrue(boxes_overlap(upper,bounds(crab.parts[0])))

    def test_open_door_straps_are_at_two_heights(self):
        mesh=build_model('door_open')
        lower,upper=bounds(mesh.parts[13]),bounds(mesh.parts[14])
        self.assertLess(lower[2][1],upper[2][0])
        for key in ('door_open_double_left','door_open_double_right'):
            mesh=build_model(key)
            lower,upper=bounds(mesh.parts[5]),bounds(mesh.parts[6])
            self.assertLess(lower[2][1],upper[2][0])
            handle=bounds(mesh.parts[7])
            self.assertAlmostEqual(handle[0][0],handle[0][1])
            self.assertGreater(handle[2][1]-handle[2][0],0.08)
            part=mesh.parts[7].mesh
            face=part.faces[0]
            a,b,c=(part.vertices[i] for i in face.indices[:3])
            nx=(b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1])
            self.assertGreater(nx if key.endswith('left') else -nx,0.0)


if __name__ == '__main__':
    unittest.main()
